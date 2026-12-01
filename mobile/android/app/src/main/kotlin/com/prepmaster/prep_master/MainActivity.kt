package com.prepmaster.prep_master

import android.media.AudioAttributes
import android.media.MediaPlayer
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

/**
 * Dinleme parçalarının MP3'lerini (ses.prepkampus.com) Android'in kendi MediaPlayer'ı ile çalar.
 * Ek bir Flutter paketi gerekmez. Dart tarafı: lib/services/lecture_audio.dart ("prepkampus/audio").
 * Aynı anda tek bir parça çalınır; yeni "load" önceki oynatıcıyı kapatır.
 */
class MainActivity : FlutterActivity() {
    private var channel: MethodChannel? = null
    private var player: MediaPlayer? = null
    private var prepared = false
    private var speed = 1.0f

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        val ch = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "prepkampus/audio")
        channel = ch
        ch.setMethodCallHandler { call, result ->
            try {
                when (call.method) {
                    "load" -> {
                        load(call.argument<String>("url") ?: "")
                        result.success(null)
                    }
                    "play" -> {
                        val p = player
                        if (prepared && p != null) {
                            p.start()
                            applySpeed(p)
                        }
                        result.success(prepared)
                    }
                    "pause" -> {
                        val p = player
                        if (prepared && p != null && p.isPlaying) p.pause()
                        result.success(null)
                    }
                    "seek" -> {
                        val p = player
                        if (prepared && p != null) p.seekTo(call.argument<Int>("ms") ?: 0)
                        result.success(null)
                    }
                    "speed" -> {
                        speed = (call.argument<Double>("speed") ?: 1.0).toFloat()
                        // Duraklatılmış oynatıcıda hız ayarı bazı Android sürümlerinde çalmayı başlatır;
                        // bu yüzden yalnızca çalarken uygulanır, değilse bir sonraki "play"de uygulanır.
                        val p = player
                        if (prepared && p != null && p.isPlaying) applySpeed(p)
                        result.success(null)
                    }
                    "state" -> {
                        val p = player
                        result.success(
                            mapOf(
                                "prepared" to prepared,
                                "playing" to (prepared && p != null && p.isPlaying),
                                "position" to (if (prepared && p != null) p.currentPosition else 0),
                                "duration" to (if (prepared && p != null) p.duration else 0),
                            )
                        )
                    }
                    "release" -> {
                        releasePlayer()
                        result.success(null)
                    }
                    else -> result.notImplemented()
                }
            } catch (e: Exception) {
                result.error("audio", e.message, null)
            }
        }
    }

    private fun load(url: String) {
        releasePlayer()
        val mp = MediaPlayer()
        mp.setAudioAttributes(
            AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                .build()
        )
        mp.setOnPreparedListener {
            prepared = true
            channel?.invokeMethod("prepared", mapOf("duration" to it.duration))
        }
        mp.setOnCompletionListener { channel?.invokeMethod("completed", null) }
        mp.setOnErrorListener { _, what, extra ->
            prepared = false
            channel?.invokeMethod("error", "$what/$extra")
            true
        }
        player = mp
        mp.setDataSource(url)
        mp.prepareAsync()
    }

    private fun applySpeed(p: MediaPlayer) {
        try {
            p.playbackParams = p.playbackParams.setSpeed(speed)
        } catch (_: Exception) {
            // Hız desteklenmiyorsa normal hızda devam eder.
        }
    }

    private fun releasePlayer() {
        prepared = false
        player?.let {
            try {
                it.reset()
                it.release()
            } catch (_: Exception) {
            }
        }
        player = null
    }

    override fun onDestroy() {
        releasePlayer()
        super.onDestroy()
    }
}
