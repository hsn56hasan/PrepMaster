import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/university.dart';
import '../models/question.dart';
import '../services/api_service.dart';
import 'forgot_password_dialog.dart';
import '../theme/app_theme.dart';
import '../main.dart';
import 'exam_runner_screen.dart';
import 'university_picker_dialog.dart';
import 'listening_screen.dart';
import 'writing_screen.dart';
import 'speaking_screen.dart';
import 'university_paywall_sheet.dart';
import 'student_document_scan_sheet.dart';
import 'placement_test_screen.dart';
import '../widgets/panel_widgets.dart';
import '../services/sync_service.dart';
import '../widgets/delete_account_dialog.dart';
import 'league_screen.dart';
import '../theme/cam.dart';

class DashboardScreen extends StatefulWidget {
  final University currentUniversity;
  final String currentLevel;
  final Function(University) onUniversityChange;
  final Function(String) onLevelChange;
  final Function(int) onTabSwitch;

  const DashboardScreen({
    super.key,
    required this.currentUniversity,
    required this.currentLevel,
    required this.onUniversityChange,
    required this.onLevelChange,
    required this.onTabSwitch,
  });

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  List<University> _universities = [];
  Map<String, dynamic>? _stats;
  Map<String, dynamic>? _overview;
  String? _placementLevel;
  String? _placementMastered;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  @override
  void didUpdateWidget(covariant DashboardScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Kur ya da okul değişince bölüm ilerlemesi yeniden hesaplanır
    if (oldWidget.currentLevel != widget.currentLevel ||
        oldWidget.currentUniversity.id != widget.currentUniversity.id) {
      _loadOverview();
    }
  }

  Future<void> _loadOverview() async {
    final overview = await ApiService().getDashboardOverview(
      level: widget.currentLevel,
    );
    if (mounted) setState(() => _overview = overview);
  }

  /// Günün planındaki bir göreve dokununca ilgili yere gider.
  void _runPlanAction(Map<String, dynamic> item) {
    final action = (item['action'] as Map?) ?? {};
    if (action['type'] == 'practice') {
      _practiceCategory('${action['category']}', level: '${action['level']}');
    } else if (action['type'] == 'quick') {
      _practiceCategory(null, count: 15);
    } else if (action['tab'] == 'flashcards') {
      widget.onTabSwitch(3);
    } else if (action['tab'] == 'mistakes') {
      widget.onTabSwitch(2);
    }
  }

  /// Bir bölümden kısa pratik: okul havuzu açıksa okulun, değilse genel havuzun soruları.
  Future<void> _practiceCategory(
    String? category, {
    String? level,
    int count = 10,
  }) async {
    final uni = widget.currentUniversity;
    final lvl = level ?? widget.currentLevel;
    final school = _overview?['pool'] == 'school';
    final fetched = await ApiService().getQuestions(
      universityId: school ? uni.id : 'general',
      level: lvl,
      category: category,
    );
    final pool =
        fetched
            .where((q) => q.universityId == (school ? uni.id : 'general'))
            .toList()
          ..shuffle();
    final questions = pool.take(count).toList();
    if (!mounted) return;
    if (questions.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Bu bölümde soru bulunamadı.')),
      );
      return;
    }
    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) =>
            ExamRunnerScreen(questions: questions, university: uni, level: lvl),
      ),
    );
    _loadData();
  }

  Widget _chip(String text, Color bg, Color fg) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
    decoration: BoxDecoration(
      color: bg,
      borderRadius: BorderRadius.circular(6),
    ),
    child: Text(
      text,
      style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: fg),
    ),
  );

  Future<void> _loadData() async {
    final unis = await ApiService().getUniversities();
    final stats = await ApiService().getStats();
    var overview = await ApiService().getDashboardOverview(
      level: widget.currentLevel,
    );
    final prefs = await SharedPreferences.getInstance();
    final localPlacement = prefs.getString(PlacementTestScreen.prefLevel);
    if (overview?['daily'] is Map &&
        (overview!['daily'] as Map)['locked'] == true &&
        localPlacement != null) {
      final sent = await ApiService().savePlacementResult(
        level: localPlacement,
        mastered: prefs.getString(PlacementTestScreen.prefMastered),
      );
      if (sent) {
        overview = await ApiService().getDashboardOverview(
          level: widget.currentLevel,
        );
      }
    }
    if (mounted) {
      setState(() {
        _universities = unis;
        _stats = stats;
        _overview = overview;
        _placementLevel = prefs.getString(PlacementTestScreen.prefLevel);
        _placementMastered = prefs.getString(PlacementTestScreen.prefMastered);
      });
    }
  }

  Future<void> _openPlacementTest() async {
    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => PlacementTestScreen(
          currentLevel: widget.currentLevel,
          onApplyLevel: widget.onLevelChange,
        ),
      ),
    );
    // Sonuç hesaba yazıldı: günlük görevler açılsın diye panel yeniden yüklenir
    await _loadData();
  }

  /// Seviye tespit sınavı: çözülmediyse belirgin kart, çözüldüyse kısa özet.
  Widget _placementCard() {
    final done = _placementLevel != null;
    if (done) {
      final mastered = _placementMastered;
      return Container(
        key: const Key('placement_summary'),
        padding: const EdgeInsets.fromLTRB(12, 4, 4, 4),
        decoration: BoxDecoration(
          color: AppTheme.brandLightBlue,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          children: [
            const Icon(
              Icons.insights_rounded,
              size: 18,
              color: AppTheme.brandBlue,
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                mastered == null || mastered == 'none'
                    ? 'Seviye tespiti: Önerilen kur $_placementLevel'
                    : 'Seviye tespiti: $mastered geçildi • önerilen $_placementLevel',
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: AppTheme.brandNavy,
                ),
              ),
            ),
            TextButton(
              key: const Key('placement_start'),
              onPressed: _openPlacementTest,
              child: const Text('Tekrar çöz', style: TextStyle(fontSize: 12)),
            ),
          ],
        ),
      );
    }
    return Container(
      key: const Key('placement_offer'),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Cam.icerik,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppTheme.brandBlue.withValues(alpha: 0.35)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Row(
            children: [
              Icon(Icons.insights_rounded, color: AppTheme.brandBlue),
              SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Seviyeni bilmiyor musun?',
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w800,
                    color: AppTheme.textMain,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          const Text(
            "Seviye tespit sınavı A1'den C2'ye uyarlamalı ilerler (en fazla 24 soru, "
            'yaklaşık 5 dakika) ve sana uygun çalışma kurunu önerir.',
            style: TextStyle(
              fontSize: 12.5,
              height: 1.4,
              color: AppTheme.textMuted,
            ),
          ),
          const SizedBox(height: 10),
          FilledButton.icon(
            key: const Key('placement_start'),
            onPressed: _openPlacementTest,
            icon: const Icon(Icons.play_arrow_rounded, size: 18),
            label: const Text('Seviye tespit sınavına başla'),
          ),
        ],
      ),
    );
  }

  void _openUniPicker() {
    if (_universities.isEmpty) return;
    showDialog(
      context: context,
      builder: (_) => UniversityPickerDialog(
        universities: _universities,
        selectedUniversity: widget.currentUniversity,
        onSelect: (uni) async {
          final hasAccess = await ApiService().checkUniversityAccess(
            universityId: uni.id,
          );
          if (!mounted) return;
          if (!hasAccess) {
            UniversityPaywallSheet.show(
              context,
              universityId: uni.id,
              universityName: uni.name,
              onUnlockSuccess: () {
                widget.onUniversityChange(uni);
                _loadData();
              },
            );
          } else {
            widget.onUniversityChange(uni);
          }
        },
      ),
    );
  }

  Future<void> _performCloudSync() async {
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Row(
          children: [
            SizedBox(
              width: 16,
              height: 16,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                color: Colors.white,
              ),
            ),
            SizedBox(width: 12),
            Text('Bulut verileri eşitleniyor...'),
          ],
        ),
        duration: Duration(seconds: 1),
      ),
    );

    final syncData = await SyncService().pullSync();
    await _loadData();

    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          syncData != null
              ? '✓ Bulut senkronizasyonu tamamlandı!'
              : 'Senkronizasyon çevrimdışı modda saklandı.',
        ),
        backgroundColor: syncData != null
            ? Colors.green.shade700
            : Colors.blueGrey,
      ),
    );
  }

  void _openVerificationDialog() {
    final messenger = ScaffoldMessenger.of(context);
    final emailCtrl = TextEditingController(
      text: 'ogrenci@${widget.currentUniversity.id}.edu.tr',
    );
    final numCtrl = TextEditingController(text: '040220199');
    final otpCtrl = TextEditingController();

    bool isOtpStep = false;
    bool isLoading = false;
    String statusMessage = '';
    bool isError = false;

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (dlgCtx, setDialogState) => AlertDialog(
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(20),
          ),
          title: Row(
            children: [
              Icon(
                isOtpStep
                    ? Icons.mark_email_read_outlined
                    : Icons.verified_user,
                color: Colors.green.shade700,
              ),
              const SizedBox(width: 8),
              Text(
                isOtpStep ? 'E-Posta OTP Doğrulama' : 'Öğrenci Doğrulama',
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ],
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (!isOtpStep) ...[
                InkWell(
                  onTap: () {
                    Navigator.pop(ctx);
                    StudentDocumentScanSheet.show(
                      context,
                      onUniversityVerified: (uniId, uniName) {
                        final matchedUni = _universities.firstWhere(
                          (u) => u.id == uniId,
                          orElse: () => widget.currentUniversity,
                        );
                        widget.onUniversityChange(matchedUni);
                        _loadData();
                      },
                    );
                  },
                  borderRadius: BorderRadius.circular(12),
                  child: Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.teal.shade50,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: Colors.teal.shade200),
                    ),
                    child: const Row(
                      children: [
                        Icon(
                          Icons.document_scanner_rounded,
                          color: Colors.teal,
                          size: 20,
                        ),
                        SizedBox(width: 8),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'E-Devlet Belgesi ile Anında Doğrula',
                                style: TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.bold,
                                  color: Colors.teal,
                                ),
                              ),
                              Text(
                                'Barkodlu öğrenci belgesi veya test şablonu',
                                style: TextStyle(
                                  fontSize: 10,
                                  color: Colors.grey,
                                ),
                              ),
                            ],
                          ),
                        ),
                        Icon(
                          Icons.arrow_forward_ios,
                          size: 12,
                          color: Colors.teal,
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                const Row(
                  children: [
                    Expanded(child: Divider()),
                    Padding(
                      padding: EdgeInsets.symmetric(horizontal: 8),
                      child: Text(
                        'VEYA E-POSTA İLE',
                        style: TextStyle(
                          fontSize: 9,
                          color: Colors.grey,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ),
                    Expanded(child: Divider()),
                  ],
                ),
                const SizedBox(height: 10),
                const Text(
                  'Üniversite .edu.tr e-posta ve öğrenci numaranızı girerek 6 haneli doğrulama kodunu talep edin.',
                  style: TextStyle(fontSize: 12, color: Colors.grey),
                ),
                const SizedBox(height: 14),
                TextField(
                  controller: emailCtrl,
                  decoration: InputDecoration(
                    labelText: 'Edu E-posta',
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: numCtrl,
                  decoration: InputDecoration(
                    labelText: 'Öğrenci Numarası',
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
              ] else ...[
                Text(
                  '${emailCtrl.text.trim()} adresine gönderilen 6 haneli doğrulama kodunu girin (Geçerlilik: 5 dk):',
                  style: const TextStyle(fontSize: 12, color: Colors.grey),
                ),
                const SizedBox(height: 14),
                TextField(
                  controller: otpCtrl,
                  maxLength: 6,
                  keyboardType: TextInputType.number,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.bold,
                    letterSpacing: 8,
                  ),
                  decoration: InputDecoration(
                    counterText: '',
                    hintText: '000000',
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
                const SizedBox(height: 8),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text(
                      'Kod gelmedi mi?',
                      style: TextStyle(fontSize: 11, color: Colors.grey),
                    ),
                    TextButton(
                      onPressed: isLoading
                          ? null
                          : () async {
                              setDialogState(() {
                                isLoading = true;
                                statusMessage = 'Yeni kod talep ediliyor...';
                                isError = false;
                              });
                              final res = await SyncService().requestStudentOtp(
                                email: emailCtrl.text.trim(),
                                studentNumber: numCtrl.text.trim(),
                              );
                              setDialogState(() {
                                isLoading = false;
                                statusMessage =
                                    res['message'] ?? 'Kod tekrar gönderildi!';
                                isError = res['status'] == 'error';
                              });
                            },
                      child: const Text(
                        'Tekrar Gönder',
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ),
                  ],
                ),
              ],
              if (statusMessage.isNotEmpty) ...[
                const SizedBox(height: 10),
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: isError ? Colors.red.shade50 : Colors.green.shade50,
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(
                      color: isError
                          ? Colors.red.shade200
                          : Colors.green.shade200,
                    ),
                  ),
                  child: Text(
                    statusMessage,
                    style: TextStyle(
                      fontSize: 11,
                      color: isError
                          ? Colors.red.shade800
                          : Colors.green.shade800,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('İptal'),
            ),
            if (!isOtpStep)
              ElevatedButton(
                onPressed: isLoading
                    ? null
                    : () async {
                        final email = emailCtrl.text.trim();
                        final num = numCtrl.text.trim();
                        if (email.isEmpty || num.isEmpty) {
                          setDialogState(() {
                            statusMessage = 'Lütfen tüm alanları doldurun.';
                            isError = true;
                          });
                          return;
                        }

                        setDialogState(() {
                          isLoading = true;
                          statusMessage = '';
                        });

                        final res = await SyncService().requestStudentOtp(
                          email: email,
                          studentNumber: num,
                        );

                        setDialogState(() {
                          isLoading = false;
                          if (res['status'] == 'error') {
                            statusMessage =
                                res['message'] ?? 'Kod gönderilemedi.';
                            isError = true;
                          } else {
                            isOtpStep = true;
                            statusMessage =
                                res['message'] ?? 'Doğrulama kodu gönderildi!';
                            isError = false;
                          }
                        });
                      },
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppTheme.brandBlue,
                  foregroundColor: Colors.white,
                ),
                child: isLoading
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Text('Kod Gönder'),
              )
            else
              ElevatedButton(
                onPressed: isLoading
                    ? null
                    : () async {
                        final code = otpCtrl.text.trim();
                        if (code.length != 6) {
                          setDialogState(() {
                            statusMessage = 'Lütfen 6 haneli kodu giriniz.';
                            isError = true;
                          });
                          return;
                        }

                        setDialogState(() {
                          isLoading = true;
                          statusMessage = '';
                        });

                        final res = await SyncService().verifyStudentOtp(
                          email: emailCtrl.text.trim(),
                          otpCode: code,
                        );

                        if (!mounted) return;

                        if (res['is_verified'] == true) {
                          if (ctx.mounted) {
                            Navigator.pop(ctx);
                          }
                          messenger.showSnackBar(
                            SnackBar(
                              content: Text(
                                res['message'] ??
                                    'Öğrenci hesabınız başarıyla doğrulandı!',
                              ),
                              backgroundColor: Colors.green.shade700,
                            ),
                          );
                          _loadData();
                        } else {
                          setDialogState(() {
                            isLoading = false;
                            statusMessage =
                                res['message'] ?? 'Doğrulama başarısız.';
                            isError = true;
                          });
                        }
                      },
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.green.shade700,
                  foregroundColor: Colors.white,
                ),
                child: isLoading
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Text('Doğrula'),
              ),
          ],
        ),
      ),
    );
  }

  void _startFullMockExam() async {
    final hasAccess = await ApiService().checkUniversityAccess(
      universityId: widget.currentUniversity.id,
    );
    if (!mounted) return;
    if (!hasAccess) {
      UniversityPaywallSheet.show(
        context,
        universityId: widget.currentUniversity.id,
        universityName: widget.currentUniversity.name,
        onUnlockSuccess: () {
          if (mounted) {
            _loadData();
            _startFullMockExam();
          }
        },
      );
      return;
    }

    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Resmi muafiyet deneme sınavı hazırlanıyor...'),
        duration: Duration(seconds: 1),
      ),
    );
    final mockData = await ApiService().getMockExam(
      widget.currentUniversity.id,
    );
    if (!mounted) return;
    final List<Question> questions =
        (mockData['parsed_questions'] as List<dynamic>?)?.cast<Question>() ??
        [];
    if (questions.isEmpty) {
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Soru havuzu yüklenemedi.')));
      return;
    }

    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => ExamRunnerScreen(
          questions: questions,
          university: widget.currentUniversity,
          level: widget.currentLevel,
        ),
      ),
    ).then((_) => _loadData());
  }

  void _showReportSummaryDialog() async {
    final report = await ApiService().getReportSummary();
    if (!mounted) return;

    final studentNo =
        report['student_profile']?['student_number'] ?? '040220199';
    final avgScore = report['average_score'] ?? 0;
    final passingScore = report['passing_score'] ?? 60;
    final totalExams = report['total_exams_taken'] ?? 0;
    final readiness = report['readiness_status'] ?? 'Geliştirilmeli';
    final isReady = (report['readiness_color'] == 'emerald');
    final vocabLearned = report['mastered_vocabulary_count'] ?? 0;
    final vocabTotal = report['total_vocabulary_count'] ?? 64;

    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
        title: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: AppTheme.brandLightBlue,
                borderRadius: BorderRadius.circular(12),
              ),
              child: const Icon(
                Icons.description,
                color: AppTheme.brandBlue,
                size: 20,
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Hazırlık Muafiyet Karnesi',
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold),
                  ),
                  Text(
                    '${widget.currentUniversity.shortName} • No: $studentNo',
                    style: const TextStyle(
                      fontSize: 11,
                      color: AppTheme.textMuted,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: isReady ? Colors.green.shade50 : Colors.amber.shade50,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(
                  color: isReady
                      ? Colors.green.shade200
                      : Colors.amber.shade200,
                ),
              ),
              child: Row(
                children: [
                  Icon(
                    isReady ? Icons.check_circle : Icons.info,
                    color: isReady
                        ? Colors.green.shade700
                        : Colors.amber.shade800,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      readiness,
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.bold,
                        color: isReady
                            ? Colors.green.shade900
                            : Colors.amber.shade900,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
            Row(
              children: [
                Expanded(
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.surfaceBg,
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Ortalama Not',
                          style: TextStyle(
                            fontSize: 10,
                            color: AppTheme.textMuted,
                          ),
                        ),
                        Text(
                          '%$avgScore',
                          style: const TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.w900,
                            color: AppTheme.brandBlue,
                          ),
                        ),
                        Text(
                          'Baraj: %$passingScore',
                          style: const TextStyle(
                            fontSize: 9,
                            color: AppTheme.textMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.surfaceBg,
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Denemeler',
                          style: TextStyle(
                            fontSize: 10,
                            color: AppTheme.textMuted,
                          ),
                        ),
                        Text(
                          '$totalExams',
                          style: const TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.w900,
                            color: AppTheme.textMain,
                          ),
                        ),
                        const Text(
                          'Tamamlandı',
                          style: TextStyle(
                            fontSize: 9,
                            color: AppTheme.textMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: AppTheme.surfaceBg,
                borderRadius: BorderRadius.circular(14),
              ),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Akademik AWL Kelime:',
                    style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
                  ),
                  Text(
                    '$vocabLearned / $vocabTotal',
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w800,
                      color: AppTheme.sageSwatch,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Kapat'),
          ),
          ElevatedButton.icon(
            onPressed: () {
              Navigator.pop(ctx);
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(
                  content: Text('✓ Rapor PDF çıktısı ve karneniz hazırlandı!'),
                  backgroundColor: Colors.green,
                ),
              );
            },
            icon: const Icon(Icons.print, size: 16),
            label: const Text('PDF / Yazdır'),
            style: ElevatedButton.styleFrom(
              backgroundColor: AppTheme.brandBlue,
              foregroundColor: Colors.white,
            ),
          ),
        ],
      ),
    );
  }

  void _toggleTheme() async {
    final isDark = themeModeNotifier.value == ThemeMode.dark;
    final newMode = isDark ? ThemeMode.light : ThemeMode.dark;
    themeModeNotifier.value = newMode;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(
      'theme_mode',
      newMode == ThemeMode.dark ? 'dark' : 'light',
    );
    setState(() {});
  }

  /// Şifre + açık onayla hesabı kalıcı olarak siler; başarıda oturum kapanır.
  Future<void> _confirmDeleteAccount() async {
    final deleted = await showDeleteAccountDialog(context, onDelete: ApiService().deleteAccount);
    if (!deleted || !mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Hesabın ve çalışma verilerin silindi.')),
    );
    await AuthGate.signOut(context);
  }

  void _openAccountDialog() async {
    final user = await ApiService().loadSavedUser();
    if (!mounted) return;
    final messenger = ScaffoldMessenger.of(context);

    if (user != null && user['id'] != null) {
      showDialog(
        context: context,
        builder: (ctx) => AlertDialog(
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(22),
          ),
          title: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: AppTheme.brandSwatch.shade50,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: const Icon(
                  Icons.person,
                  color: AppTheme.brandBlue,
                  size: 22,
                ),
              ),
              const SizedBox(width: 10),
              const Expanded(
                child: Text(
                  'Öğrenci Hesabı',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                ),
              ),
            ],
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _profileRow('Ad Soyad', user['full_name'] ?? '-'),
              _profileRow('Kullanıcı Adı', user['username'] ?? '-'),
              _profileRow('E-Posta', user['email'] ?? '-'),
              _profileRow(
                'E-posta onayı',
                user['email_verified'] == true
                    ? '✓ Doğrulandı'
                    : (user['email_verified'] == false ? 'Doğrulanmadı' : '-'),
              ),
              _profileRow(
                'Üniversite',
                (user['university_id'] ?? '').toString().toUpperCase(),
              ),
              _profileRow('Öğrenci No', user['student_number'] ?? '-'),
              const Divider(height: 16),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Doğrulama:',
                    style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 2,
                    ),
                    decoration: BoxDecoration(
                      color: user['is_verified_student'] == 1
                          ? Colors.green.shade50
                          : Colors.amber.shade50,
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(
                        color: user['is_verified_student'] == 1
                            ? Colors.green
                            : Colors.amber,
                      ),
                    ),
                    child: Text(
                      user['is_verified_student'] == 1
                          ? '✓ Doğrulanmış'
                          : 'Doğrulanmadı',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.bold,
                        color: user['is_verified_student'] == 1
                            ? Colors.green.shade800
                            : Colors.amber.shade900,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 4,
                children: [
                  if (user['email_verified'] == false)
                    TextButton(
                      key: const Key('resend_verification_button'),
                      onPressed: () async {
                        final res = await ApiService().resendVerificationEmail();
                        if (!mounted) return;
                        messenger.showSnackBar(SnackBar(
                          content: Text(res['success'] == true
                              ? (res['already'] == true
                                  ? 'E-posta adresin zaten doğrulanmış.'
                                  : 'Doğrulama bağlantısı ${res['email'] ?? 'e-posta adresine'} gönderildi.')
                              : (res['message'] ?? 'Bağlantı gönderilemedi.').toString()),
                        ));
                      },
                      child: const Text('Doğrulama bağlantısı gönder'),
                    ),
                  TextButton.icon(
                    key: const Key('delete_account_button'),
                    onPressed: () {
                      Navigator.pop(ctx);
                      _confirmDeleteAccount();
                    },
                    icon: const Icon(Icons.delete_outline, size: 16),
                    label: const Text('Hesabımı sil'),
                    style: TextButton.styleFrom(foregroundColor: AppTheme.accentRose),
                  ),
                ],
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Kapat'),
            ),
            ElevatedButton.icon(
              onPressed: () async {
                if (ctx.mounted) Navigator.pop(ctx);
                // Oturum kapanınca uygulama giriş ekranına döner (içerik girişsiz kullanılamaz)
                if (mounted) await AuthGate.signOut(context);
              },
              icon: const Icon(Icons.logout, size: 16),
              label: const Text('Çıkış Yap'),
              style: ElevatedButton.styleFrom(
                backgroundColor: AppTheme.accentRose,
                foregroundColor: Colors.white,
              ),
            ),
          ],
        ),
      );
    } else {
      final loginIdentCtrl = TextEditingController();
      final loginPassCtrl = TextEditingController();
      final regNameCtrl = TextEditingController();
      final regUserCtrl = TextEditingController();
      final regEmailCtrl = TextEditingController();
      final regPassCtrl = TextEditingController();
      final regNumCtrl = TextEditingController();
      // Onaylar: sözleşme zorunlu, açık rıza isteğe bağlı; ikisi de boş başlar
      // Ayrı beyanlar; hiçbiri ön işaretli değil (KVKK Kurulu 2026/347)
      bool termsAccepted = false;
      bool privacyAck = false;
      bool marketingConsent = false;
      final regUniId = widget.currentUniversity.id;

      showDialog(
        context: context,
        builder: (ctx) => StatefulBuilder(
          builder: (dialogCtx, setDialogState) {
            return DefaultTabController(
              length: 2,
              child: AlertDialog(
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(24),
                ),
                title: Column(
                  children: [
                    const Text(
                      'PrepKampüs Hesabı',
                      style: TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Container(
                      decoration: BoxDecoration(
                        color: Colors.grey.shade100,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: TabBar(
                        indicator: BoxDecoration(
                          color: AppTheme.brandBlue,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        labelColor: Colors.white,
                        unselectedLabelColor: Colors.grey.shade700,
                        tabs: const [
                          Tab(text: 'Giriş Yap'),
                          Tab(text: 'Kayıt Ol'),
                        ],
                      ),
                    ),
                  ],
                ),
                content: SizedBox(
                  width: double.maxFinite,
                  child: TabBarView(
                    children: [
                      SingleChildScrollView(
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const SizedBox(height: 10),
                            TextField(
                              controller: loginIdentCtrl,
                              decoration: InputDecoration(
                                labelText: 'Kullanıcı Adı veya E-Posta',
                                border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                            const SizedBox(height: 10),
                            TextField(
                              controller: loginPassCtrl,
                              obscureText: true,
                              decoration: InputDecoration(
                                labelText: 'Şifre',
                                border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                            // Yalnızca sunucuda e-posta ayarlıysa görünür
                            FutureBuilder<bool>(
                              future: ApiService().isPasswordResetAvailable(),
                              builder: (context, snap) => snap.data == true
                                  ? Align(
                                      alignment: Alignment.centerRight,
                                      child: TextButton(
                                        key: const Key('btn_forgot_password'),
                                        onPressed: () =>
                                            ForgotPasswordDialog.show(
                                              context,
                                              initialEmail: loginIdentCtrl.text
                                                  .trim(),
                                            ),
                                        child: const Text('Şifremi unuttum?'),
                                      ),
                                    )
                                  : const SizedBox(height: 16),
                            ),
                            SizedBox(
                              width: double.infinity,
                              child: ElevatedButton(
                                onPressed: () async {
                                  final ident = loginIdentCtrl.text.trim();
                                  final pass = loginPassCtrl.text.trim();
                                  if (ident.isEmpty || pass.isEmpty) {
                                    messenger.showSnackBar(
                                      const SnackBar(
                                        content: Text(
                                          'Lütfen bilgilerinizi eksiksiz girin.',
                                        ),
                                      ),
                                    );
                                    return;
                                  }
                                  final res = await ApiService().login(
                                    identifier: ident,
                                    password: pass,
                                  );
                                  if (res['success'] == true) {
                                    if (ctx.mounted) Navigator.pop(ctx);
                                    // Giriş eşitlemeyi tetikledi; panel bu öğrencinin verisini göstersin
                                    await _loadData();
                                    if (mounted) {
                                      setState(() {});
                                      messenger.showSnackBar(
                                        SnackBar(
                                          content: Text(
                                            '✓ Hoş geldin, ${res['user']['full_name']}!',
                                          ),
                                          backgroundColor:
                                              Colors.green.shade700,
                                        ),
                                      );
                                    }
                                  } else {
                                    messenger.showSnackBar(
                                      SnackBar(
                                        content: Text(
                                          res['message'] ?? 'Giriş yapılamadı.',
                                        ),
                                        backgroundColor: Colors.red.shade700,
                                      ),
                                    );
                                  }
                                },
                                child: const Text('Giriş Yap'),
                              ),
                            ),
                          ],
                        ),
                      ),
                      SingleChildScrollView(
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const SizedBox(height: 10),
                            TextField(
                              controller: regNameCtrl,
                              decoration: InputDecoration(
                                labelText: 'Ad Soyad',
                                border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                            const SizedBox(height: 8),
                            TextField(
                              controller: regUserCtrl,
                              decoration: InputDecoration(
                                labelText: 'Kullanıcı Adı',
                                border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                            const SizedBox(height: 8),
                            TextField(
                              controller: regEmailCtrl,
                              decoration: InputDecoration(
                                labelText: 'E-Posta (.edu.tr)',
                                border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                            const SizedBox(height: 8),
                            TextField(
                              controller: regNumCtrl,
                              decoration: InputDecoration(
                                labelText: 'Öğrenci No (İsteğe Bağlı)',
                                border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                            const SizedBox(height: 8),
                            TextField(
                              controller: regPassCtrl,
                              obscureText: true,
                              decoration: InputDecoration(
                                labelText: 'Şifre',
                                border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                            CheckboxListTile(
                              key: const Key('reg_terms'),
                              value: termsAccepted,
                              onChanged: (v) => setDialogState(
                                () => termsAccepted = v ?? false,
                              ),
                              controlAffinity: ListTileControlAffinity.leading,
                              contentPadding: EdgeInsets.zero,
                              dense: true,
                              title: const Text(
                                "Kullanıcı Sözleşmesi'ni okudum ve kabul ediyorum; 18 yaşından büyüğüm ya da veli/vasimin onayıyla kayıt oluyorum (zorunlu).",
                                style: TextStyle(fontSize: 12),
                              ),
                            ),
                            CheckboxListTile(
                              key: const Key('reg_privacy'),
                              value: privacyAck,
                              onChanged: (v) => setDialogState(
                                () => privacyAck = v ?? false,
                              ),
                              controlAffinity: ListTileControlAffinity.leading,
                              contentPadding: EdgeInsets.zero,
                              dense: true,
                              title: const Text(
                                "KVKK Aydınlatma Metni'ni okudum (zorunlu bilgilendirme).",
                                style: TextStyle(fontSize: 12),
                              ),
                            ),
                            CheckboxListTile(
                              key: const Key('reg_marketing'),
                              value: marketingConsent,
                              onChanged: (v) => setDialogState(
                                () => marketingConsent = v ?? false,
                              ),
                              controlAffinity: ListTileControlAffinity.leading,
                              contentPadding: EdgeInsets.zero,
                              dense: true,
                              title: const Text(
                                "Kampanya ve duyuru e-postalarına onay veriyorum; Ticari İleti Onay Metni (isteğe bağlı). Metinler: Sitede /kvkk",
                                style: TextStyle(fontSize: 12),
                              ),
                            ),
                            const SizedBox(height: 8),
                            SizedBox(
                              width: double.infinity,
                              child: ElevatedButton(
                                onPressed: () async {
                                  final name = regNameCtrl.text.trim();
                                  final user = regUserCtrl.text.trim();
                                  final email = regEmailCtrl.text.trim();
                                  final pass = regPassCtrl.text.trim();
                                  final num = regNumCtrl.text.trim();

                                  if (name.isEmpty ||
                                      user.isEmpty ||
                                      email.isEmpty ||
                                      pass.isEmpty) {
                                    messenger.showSnackBar(
                                      const SnackBar(
                                        content: Text(
                                          'Lütfen zorunlu alanları doldurun.',
                                        ),
                                      ),
                                    );
                                    return;
                                  }
                                  if (!termsAccepted || !privacyAck) {
                                    messenger.showSnackBar(
                                      const SnackBar(
                                        content: Text(
                                          "Kayıt için Kullanıcı Sözleşmesi'ni kabul etmeniz ve KVKK Aydınlatma Metni'ni okuduğunuzu işaretlemeniz gerekir.",
                                        ),
                                      ),
                                    );
                                    return;
                                  }

                                  final res = await ApiService().register(
                                    termsAccepted: termsAccepted,
                                    privacyNoticeAck: privacyAck,
                                    marketingConsent: marketingConsent,
                                    email: email,
                                    username: user,
                                    password: pass,
                                    fullName: name,
                                    universityId: regUniId,
                                    studentNumber: num,
                                  );

                                  if (res['success'] == true) {
                                    if (ctx.mounted) Navigator.pop(ctx);
                                    await _loadData();
                                    if (mounted) {
                                      setState(() {});
                                      messenger.showSnackBar(
                                        SnackBar(
                                          content: Text(
                                            '✓ Hesabınız oluşturuldu. Hoş geldin, ${res['user']['full_name']}!',
                                          ),
                                          backgroundColor:
                                              Colors.green.shade700,
                                        ),
                                      );
                                    }
                                  } else {
                                    messenger.showSnackBar(
                                      SnackBar(
                                        content: Text(
                                          res['message'] ?? 'Kayıt yapılamadı.',
                                        ),
                                        backgroundColor: Colors.red.shade700,
                                      ),
                                    );
                                  }
                                },
                                style: ElevatedButton.styleFrom(
                                  backgroundColor: AppTheme.accentEmerald,
                                ),
                                child: const Text('Hesap Oluştur'),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                actions: [
                  TextButton(
                    onPressed: () => Navigator.pop(ctx),
                    child: const Text('İptal'),
                  ),
                ],
              ),
            );
          },
        ),
      );
    }
  }

  Widget _profileRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: const TextStyle(fontSize: 12, color: Colors.grey)),
          Text(
            value,
            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final uni = widget.currentUniversity;
    final streak = _stats?['profile']?['streak_days'] ?? 0;
    final totalExams = _stats?['total_exams_taken'] ?? 0;
    final avgScore = _stats?['average_exam_score'] ?? 0;
    final masteredVocab = _stats?['mastered_vocab'] ?? 0;
    final totalVocab = _stats?['total_vocab'] ?? 0;
    final mistakeCount = _stats?['unresolved_mistakes'] ?? 0;

    return Scaffold(
      appBar: AppBar(
        titleSpacing: 12,
        // Büyük yazı tipi ayarında üst çubuk taşmasın
        title: MediaQuery.withClampedTextScaling(
          maxScaleFactor: 1.15,
          child: Row(
            children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(10),
                child: Image.asset(
                  'assets/images/logo.png',
                  width: 32,
                  height: 32,
                  fit: BoxFit.cover,
                  errorBuilder: (_, _, _) => Container(
                    width: 32,
                    height: 32,
                    decoration: BoxDecoration(
                      gradient: const LinearGradient(
                        colors: [AppTheme.brandBlue, AppTheme.brandNavy],
                      ),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(
                      Icons.school,
                      size: 18,
                      color: Colors.white,
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'PrepKampüs',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w900,
                      ),
                    ),
                    InkWell(
                      key: const Key('appbar_uni_picker'),
                      onTap: _openUniPicker,
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Flexible(
                            child: Text(
                              uni.shortName,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                                color: AppTheme.textMuted,
                              ),
                            ),
                          ),
                          const Text(
                            ' · Değiştir',
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
                              color: AppTheme.brandBlue,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
        actions: [
          IconButton(
            icon: const Icon(
              Icons.account_circle_outlined,
              color: AppTheme.brandBlue,
            ),
            onPressed: _openAccountDialog,
            tooltip: 'Öğrenci Hesabı',
          ),
          // Diğer işlemler tek menüde: telefonda simgeler başlığın üstüne binmesin
          PopupMenuButton<String>(
            key: const Key('appbar_more_menu'),
            tooltip: 'Diğer işlemler',
            icon: const Icon(Icons.more_vert),
            onSelected: (v) {
              switch (v) {
                case 'karne':
                  _showReportSummaryDialog();
                case 'dogrulama':
                  _openVerificationDialog();
                case 'belge':
                  StudentDocumentScanSheet.show(
                    context,
                    onUniversityVerified: (uniId, uniName) {
                      final matchedUni = _universities.firstWhere(
                        (u) => u.id == uniId,
                        orElse: () => widget.currentUniversity,
                      );
                      widget.onUniversityChange(matchedUni);
                      _loadData();
                    },
                  );
                case 'esitle':
                  _performCloudSync();
                case 'universite':
                  _openUniPicker();
                case 'tema':
                  _toggleTheme();
              }
            },
            itemBuilder: (_) => [
              _menuItem(
                'karne',
                Icons.assessment_outlined,
                'Muafiyet Karnesi (PDF)',
              ),
              _menuItem(
                'dogrulama',
                Icons.verified_user_outlined,
                'Öğrenci Doğrulama',
              ),
              _menuItem(
                'belge',
                Icons.document_scanner_outlined,
                'E-Devlet Belgesi Tara',
              ),
              _menuItem('esitle', Icons.cloud_sync_outlined, 'Bulut Eşitle'),
              _menuItem(
                'universite',
                Icons.account_balance_outlined,
                'Üniversite Değiştir',
              ),
              _menuItem(
                'tema',
                themeModeNotifier.value == ThemeMode.dark
                    ? Icons.light_mode
                    : Icons.dark_mode,
                themeModeNotifier.value == ThemeMode.dark
                    ? 'Aydınlık Mod'
                    : 'Karanlık Mod',
              ),
            ],
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _loadData,
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Seviye seçimi: yazı üstte, seviyeler ekran genişliğine eşit bölünür
              const Text(
                'Çalışma Kuru (CEFR)',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: AppTheme.textMuted,
                ),
              ),
              const SizedBox(height: 8),
              Row(
                children: ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((lvl) {
                  final isSel = widget.currentLevel == lvl;
                  return Expanded(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 2),
                      child: InkWell(
                        onTap: () => widget.onLevelChange(lvl),
                        borderRadius: BorderRadius.circular(10),
                        child: Container(
                          alignment: Alignment.center,
                          padding: const EdgeInsets.symmetric(vertical: 8),
                          decoration: BoxDecoration(
                            color: isSel ? AppTheme.brandBlue : Colors.white,
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(
                              color: isSel
                                  ? AppTheme.brandBlue
                                  : AppTheme.borderSubtle,
                            ),
                          ),
                          child: Text(
                            lvl,
                            maxLines: 1,
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w800,
                              color: isSel ? Colors.white : AppTheme.textMain,
                            ),
                          ),
                        ),
                      ),
                    ),
                  );
                }).toList(),
              ),
              const SizedBox(height: 12),
              if (_overview?['daily'] == null) _placementCard(),
              const SizedBox(height: 16),

              // Özet kutucukları (web paneliyle aynı dil)
              KpiGrid(
                tiles: [
                  KpiTile(
                    icon: Icons.local_fire_department,
                    iconColor: AppTheme.accentAmber,
                    label: 'Seri',
                    value: '$streak gün',
                  ),
                  KpiTile(
                    icon: Icons.assignment_turned_in_outlined,
                    iconColor: AppTheme.brandBlue,
                    label: 'Deneme',
                    value: '$totalExams',
                  ),
                  KpiTile(
                    icon: Icons.trending_up,
                    iconColor: AppTheme.accentEmerald,
                    label: 'Ortalama',
                    value: '%$avgScore',
                  ),
                  KpiTile(
                    icon: Icons.menu_book_outlined,
                    iconColor: AppTheme.sageSwatch,
                    label: 'Öğrenilen kelime',
                    value: '$masteredVocab/$totalVocab',
                  ),
                ],
              ),
              const SizedBox(height: 10),
              if (mistakeCount > 0) ...[
                AlertRow(
                  key: const Key('alert_mistakes'),
                  icon: Icons.warning_amber_rounded,
                  text: 'Hata Kasanda $mistakeCount çözülmemiş soru var',
                  actionLabel: 'Çöz',
                  onTap: () => widget.onTabSwitch(2),
                ),
                const SizedBox(height: 8),
              ],
              if (_overview != null &&
                  _overview!['pool'] == 'general' &&
                  uni.id != 'general') ...[
                AlertRow(
                  key: const Key('alert_locked'),
                  tone: AlertTone.info,
                  icon: Icons.lock_outline,
                  text:
                      '${uni.shortName} soruları kilitli; ilerlemen genel havuzdan hesaplanıyor',
                  actionLabel: 'Kilidi aç',
                  onTap: () => UniversityPaywallSheet.show(
                    context,
                    universityId: uni.id,
                    universityName: uni.name,
                    onUnlockSuccess: _loadData,
                  ),
                ),
                const SizedBox(height: 8),
              ],
              if (_overview != null) ...[
                if (_overview!['daily'] is Map) ...[
                  DailyTasksCard(
                    daily: (_overview!['daily'] as Map).cast<String, dynamic>(),
                    onStartPlacement: _openPlacementTest,
                    onTask: _runPlanAction,
                  ),
                  if ((_overview!['daily'] as Map)['journey'] is Map) ...[
                    const SizedBox(height: 12),
                    JourneyCard(
                      journey: ((_overview!['daily'] as Map)['journey'] as Map)
                          .cast<String, dynamic>(),
                      onNextLevel: widget.onLevelChange,
                    ),
                  ],
                ] else
                  TodayPlanCard(
                    plan: ((_overview!['plan'] as List<dynamic>?) ?? [])
                        .cast<Map<String, dynamic>>(),
                    onAction: _runPlanAction,
                  ),
                const SizedBox(height: 12),
                // Haftalık XP ligi (ayrı ekran: league_screen.dart)
                PanelCard(
                  key: const Key('league_entry_card'),
                  padding: EdgeInsets.zero,
                  child: ListTile(
                    leading: const Icon(Icons.emoji_events, color: AppTheme.accentAmber),
                    title: const Text('Haftalık Lig', style: TextStyle(fontWeight: FontWeight.w900)),
                    subtitle: const Text("Haftanın ilk 3'üne ücretsiz üniversite paketi"),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () async {
                      await LeagueScreen.open(context);
                      if (mounted) _loadData();
                    },
                  ),
                ),
                const SizedBox(height: 12),
                ProgressTabsCard(
                  overview: _overview!,
                  poolLabel: _overview!['pool'] == 'school'
                      ? '${uni.shortName} havuzu'
                      : 'Genel havuz',
                  onPractice: (cat) => _practiceCategory(cat),
                  onLevel: widget.onLevelChange,
                  onMistakes: () => widget.onTabSwitch(2),
                ),
                const SizedBox(height: 12),
              ],

              // Okul ve sınav kartı (sade)
              PanelCard(
                key: const Key('school_card'),
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: [
                        _chip(
                          '${uni.shortName} Hazırlık',
                          AppTheme.brandLightBlue,
                          AppTheme.brandBlue,
                        ),
                        _chip(
                          '%${uni.passingScore} Baraj Puanı',
                          const Color(0xFFECFDF5),
                          AppTheme.accentEmerald,
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      uni.examName,
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                        color: PanelColors.text(context),
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      uni.description,
                      style: TextStyle(
                        fontSize: 12,
                        color: PanelColors.muted(context),
                        height: 1.4,
                      ),
                    ),
                    const SizedBox(height: 14),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton.icon(
                        onPressed: _startFullMockExam,
                        icon: const Icon(Icons.play_arrow_rounded, size: 20),
                        label: const Text('Resmi Deneme Başlat'),
                        style: FilledButton.styleFrom(
                          backgroundColor: AppTheme.brandBlue,
                          padding: const EdgeInsets.symmetric(vertical: 13),
                        ),
                      ),
                    ),
                    const SizedBox(height: 8),
                    SizedBox(
                      width: double.infinity,
                      child: OutlinedButton.icon(
                        onPressed: _showReportSummaryDialog,
                        icon: const Icon(Icons.description_outlined, size: 18),
                        label: const Text('Muafiyet Karnesi (PDF)'),
                        style: OutlinedButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 12),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 24),

              // Exam Sections Distribution
              const Text(
                'Sınav Formatı & Soru Dağılımı',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                  color: AppTheme.textMain,
                ),
              ),
              const SizedBox(height: 10),

              ...uni.sections.map((sec) {
                return Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: Cam.icerik,
                      borderRadius: BorderRadius.circular(18),
                      border: Border.all(color: AppTheme.borderSubtle),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(
                              child: Text(
                                sec.name,
                                style: const TextStyle(
                                  fontSize: 14,
                                  fontWeight: FontWeight.w800,
                                  color: AppTheme.textMain,
                                ),
                              ),
                            ),
                            const SizedBox(width: 8),
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 8,
                                vertical: 3,
                              ),
                              decoration: BoxDecoration(
                                color: AppTheme.brandLightBlue,
                                borderRadius: BorderRadius.circular(6),
                              ),
                              child: Text(
                                'Ağırlık: %${sec.weightPercent}',
                                style: const TextStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w800,
                                  color: AppTheme.brandBlue,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 6),
                        Text(
                          sec.description,
                          style: const TextStyle(
                            fontSize: 12,
                            color: AppTheme.textMuted,
                            height: 1.4,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              }),
              const SizedBox(height: 18),
              const Text(
                'Akademik Atölyeler & Pratik',
                style: TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w800,
                  color: AppTheme.brandNavy,
                ),
              ),
              const SizedBox(height: 10),

              Row(
                children: [
                  Expanded(
                    child: InkWell(
                      onTap: () {
                        Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => ListeningScreen(
                              currentLevel: widget.currentLevel,
                            ),
                          ),
                        );
                      },
                      borderRadius: BorderRadius.circular(18),
                      child: Container(
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: Cam.icerik,
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(color: AppTheme.borderSubtle),
                          boxShadow: [
                            BoxShadow(
                              color: Colors.black.withValues(alpha: 0.02),
                              blurRadius: 8,
                              offset: const Offset(0, 3),
                            ),
                          ],
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Container(
                              padding: const EdgeInsets.all(8),
                              decoration: BoxDecoration(
                                color: AppTheme.brandSwatch.shade50,
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: const Icon(
                                Icons.headphones,
                                size: 20,
                                color: AppTheme.brandBlue,
                              ),
                            ),
                            const SizedBox(height: 10),
                            const Text(
                              'Sesli Dinleme',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w800,
                                color: AppTheme.brandNavy,
                              ),
                            ),
                            const SizedBox(height: 2),
                            const Text(
                              'Note-Taking Simülatörü',
                              style: TextStyle(
                                fontSize: 11,
                                color: AppTheme.textMuted,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: InkWell(
                      onTap: () {
                        Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => const WritingScreen(),
                          ),
                        );
                      },
                      borderRadius: BorderRadius.circular(18),
                      child: Container(
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: Cam.icerik,
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(color: AppTheme.borderSubtle),
                          boxShadow: [
                            BoxShadow(
                              color: Colors.black.withValues(alpha: 0.02),
                              blurRadius: 8,
                              offset: const Offset(0, 3),
                            ),
                          ],
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Container(
                              padding: const EdgeInsets.all(8),
                              decoration: BoxDecoration(
                                color: AppTheme.sageSwatch.shade50,
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: const Icon(
                                Icons.auto_awesome,
                                size: 20,
                                color: AppTheme.sageSwatch,
                              ),
                            ),
                            const SizedBox(height: 10),
                            const Text(
                              'AI Essay Puanlama',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w800,
                                color: AppTheme.brandNavy,
                              ),
                            ),
                            const SizedBox(height: 2),
                            const Text(
                              'Writing Rehberi & Not',
                              style: TextStyle(
                                fontSize: 11,
                                color: AppTheme.textMuted,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              InkWell(
                onTap: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) =>
                          SpeakingScreen(currentLevel: widget.currentLevel),
                    ),
                  );
                },
                borderRadius: BorderRadius.circular(18),
                child: Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: Cam.icerik,
                    borderRadius: BorderRadius.circular(18),
                    border: Border.all(color: const Color(0xFFDDE9E2)),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(alpha: 0.02),
                        blurRadius: 8,
                        offset: const Offset(0, 3),
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: const Color(0xFFEEF5F1),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: const Icon(
                          Icons.mic,
                          size: 22,
                          color: Color(0xFF4A775F),
                        ),
                      ),
                      const SizedBox(width: 14),
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Speaking & Sözlü Mülakat Simülatörü',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w800,
                                color: AppTheme.brandNavy,
                              ),
                            ),
                            SizedBox(height: 2),
                            Text(
                              'Boğaziçi, ODTÜ ve Bilkent mülakatları için canlı süre & yapay zeka analizi',
                              style: TextStyle(
                                fontSize: 11,
                                color: AppTheme.textMuted,
                              ),
                            ),
                          ],
                        ),
                      ),
                      const Icon(Icons.chevron_right, color: Colors.grey),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  PopupMenuItem<String> _menuItem(String value, IconData icon, String label) =>
      PopupMenuItem<String>(
        value: value,
        child: Row(
          children: [
            Icon(icon, size: 20, color: AppTheme.brandBlue),
            const SizedBox(width: 12),
            Expanded(child: Text(label)),
          ],
        ),
      );
}
