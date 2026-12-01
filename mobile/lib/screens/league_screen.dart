import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/lesson_path.dart';
import '../models/university.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/panel_widgets.dart';
import 'web_page_screen.dart';

/// Ekranın sunucuyla konuştuğu yer; testlerde sahtesi verilir.
class LeagueApi {
  final Future<PathResponse> Function() load;
  final Future<PathResponse> Function(String nickname, bool acceptTerms) join;
  final Future<PathResponse> Function() leave;
  final Future<PathResponse> Function(int resultId, String universityId) redeem;
  final Future<List<University>> Function() universities;
  final Future<Set<String>> Function() openedPackages;
  final Future<void> Function() refreshUser;

  const LeagueApi({
    required this.load,
    required this.join,
    required this.leave,
    required this.redeem,
    required this.universities,
    required this.openedPackages,
    required this.refreshUser,
  });

  factory LeagueApi.live() {
    final api = ApiService();
    return LeagueApi(
      load: api.getLeague,
      join: (n, a) => api.joinLeague(n, acceptTerms: a),
      leave: api.leaveLeague,
      redeem: api.redeemLeagueReward,
      universities: api.getUniversities,
      openedPackages: () async {
        final prefs = await SharedPreferences.getInstance();
        final set = <String>{...?prefs.getStringList('unlocked_universities')};
        final v = prefs.getString('verified_university');
        if (v != null && v.isNotEmpty) set.add(v);
        return set;
      },
      refreshUser: () async => api.getCurrentUser(),
    );
  }
}

const _siraAdi = {1: 'birincisi', 2: 'ikincisi', 3: 'üçüncüsü'};

String leagueRankName(int rank) => _siraAdi[rank] ?? '$rank. sıradaki';

String leagueTimeLeft(int seconds) {
  final g = seconds ~/ 86400, s = (seconds % 86400) ~/ 3600, d = (seconds % 3600) ~/ 60;
  if (g > 0) return '$g gün $s saat';
  if (s > 0) return '$s saat $d dakika';
  return '${d < 1 ? 1 : d} dakika';
}

String leagueShortDate(String? iso) {
  final p = (iso ?? '').split('-');
  return p.length == 3 ? '${p[2]}.${p[1]}' : (iso ?? '');
}

/// Haftalık XP ligi (web'deki static/js/league.js ile aynı kurallar). Katılım gönüllü ve takma adla;
/// her hafta en az 5 katılımcılı ligin ilk 3'ü ücretsiz üniversite paketi kazanır, kura yok.
class LeagueScreen extends StatefulWidget {
  final LeagueApi? api;
  const LeagueScreen({super.key, this.api});

  static Future<void> open(BuildContext context) =>
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => const LeagueScreen()));

  @override
  State<LeagueScreen> createState() => _LeagueScreenState();
}

class _LeagueScreenState extends State<LeagueScreen> {
  late final LeagueApi _api = widget.api ?? LeagueApi.live();
  final _nick = TextEditingController();
  bool _terms = false;
  bool _loading = true;
  bool _busy = false;
  String? _loadError;
  String? _error;
  Map<String, dynamic>? _data;
  List<University> _unis = [];
  Set<String> _opened = {};
  final Map<int, String> _choice = {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _nick.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    final res = await _api.load();
    if (!mounted) return;
    if (res.ok && _hasPendingReward(res.data!)) {
      _unis = await _api.universities();
      _opened = await _api.openedPackages();
      if (!mounted) return;
    }
    setState(() {
      _loading = false;
      _loadError = res.ok ? null : res.error;
      if (res.ok) _data = res.data;
    });
  }

  bool _hasPendingReward(Map<String, dynamic> d) =>
      ((d['rewards'] as List?) ?? const []).any((r) => r is Map && r['status'] == 'approved');

  Future<void> _apply(Future<PathResponse> Function() call, {String? success}) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    final res = await call();
    if (!mounted) return;
    setState(() {
      _busy = false;
      if (res.ok) {
        _data = res.data;
      } else {
        _error = res.error;
      }
    });
    if (res.ok && success != null) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(success)));
    }
  }

  Future<void> _join() => _apply(() => _api.join(_nick.text.trim(), _terms));

  Future<void> _leave() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Ligden ayrıl'),
        content: const Text('Ligden ayrılırsan sıralamada görünmezsin ve bu hafta ödüle aday olamazsın. İstediğin zaman yeniden katılabilirsin.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Vazgeç')),
          TextButton(onPressed: () => Navigator.pop(c, true), child: const Text('Ayrıl')),
        ],
      ),
    );
    if (ok == true) await _apply(_api.leave);
  }

  Future<void> _redeem(int id) async {
    final uni = _choice[id];
    if (uni == null) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    final res = await _api.redeem(id, uni);
    if (!mounted) return;
    if (res.ok) {
      await _api.refreshUser();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('${res.data!['university_name'] ?? uni} paketi açıldı.')),
      );
      setState(() => _busy = false);
      await _load();
    } else {
      setState(() {
        _busy = false;
        _error = res.error;
      });
    }
  }

  void _openTerms() => WebPageScreen.open(
        context,
        title: 'Haftalık Lig Katılım Koşulları',
        url: '${ApiService().baseUrl}/kvkk#lig-kosullari',
      );

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Haftalık Lig')),
      body: _loading && _data == null
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: _data == null ? [_offline()] : _content(_data!),
              ),
            ),
    );
  }

  Widget _offline() => PanelCard(
        key: const Key('league-offline'),
        child: Column(
          children: [
            const Icon(Icons.wifi_off, size: 32),
            const SizedBox(height: 8),
            Text(_loadError ?? 'Lig bilgisi alınamadı.', textAlign: TextAlign.center),
            const SizedBox(height: 8),
            TextButton(onPressed: _load, child: const Text('Tekrar dene')),
          ],
        ),
      );

  List<Widget> _content(Map<String, dynamic> d) {
    final joined = d['joined'] == true;
    final xp = (d['xp'] as Map?) ?? const {};
    final rewards = ((d['rewards'] as List?) ?? const []).whereType<Map>().toList();
    return [
      PanelCard(
        key: const Key('league-header'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.emoji_events, color: AppTheme.accentAmber),
                const SizedBox(width: 8),
                Expanded(
                  child: Text('${d['league_name'] ?? ''} ligi',
                      style: TextStyle(fontSize: 17, fontWeight: FontWeight.w900, color: PanelColors.text(context))),
                ),
                if (joined && d['my_rank'] != null) _pill('${d['my_rank']}. sıra', AppTheme.accentRose),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              '${leagueShortDate(d['start'])} - ${leagueShortDate(d['end'])} · bitmesine '
              '${leagueTimeLeft((d['seconds_left'] as num?)?.toInt() ?? 0)} · ${d['players'] ?? 0} katılımcı',
              style: TextStyle(fontSize: 12, color: PanelColors.muted(context)),
            ),
            const SizedBox(height: 8),
            _pill('Bu hafta ${xp['week'] ?? 0} XP', AppTheme.accentAmber),
            const SizedBox(height: 10),
            Text(
              'Her hafta ligin ilk ${d['winners'] ?? 3} kişisi ücretsiz üniversite paketi kazanır '
              '(ligde en az ${d['min_players'] ?? 5} katılımcı olmalı). Sıralama yalnızca XP\'ye göre; '
              'eşitlikte o XP\'ye önce ulaşan önde. Ödüller ekibimizin kontrolünden sonra verilir. '
              'Günde en fazla ${xp['daily_cap'] ?? 250} XP kazanılır.',
              style: TextStyle(fontSize: 12, height: 1.4, color: PanelColors.muted(context)),
            ),
          ],
        ),
      ),
      if (_error != null) ...[
        const SizedBox(height: 10),
        Text(_error!, key: const Key('league-error'),
            style: const TextStyle(color: AppTheme.accentRose, fontWeight: FontWeight.w700)),
      ],
      for (final r in rewards) ...[const SizedBox(height: 12), _reward(r)],
      const SizedBox(height: 12),
      joined ? _table(d) : _joinForm(d),
    ];
  }

  Widget _pill(String text, Color color) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(color: color.withValues(alpha: 0.15), borderRadius: BorderRadius.circular(999)),
        child: Text(text, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w800, color: color)),
      );

  String _weekName(Map r) => r['week_start'] != null
      ? '${leagueShortDate(r['week_start'])} - ${leagueShortDate(r['week_end'])} haftası'
      : '${r['week']}';

  Widget _reward(Map r) {
    final id = (r['id'] as num).toInt();
    if (r['status'] == 'redeemed') {
      return PanelCard(
        child: Row(
          children: [
            const Icon(Icons.card_giftcard, color: AppTheme.accentEmerald),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                '${_weekName(r)} ${r['league_name']} ligi ödülünle '
                '${r['reward_university_name'] ?? r['reward_university']} paketi açıldı.',
              ),
            ),
          ],
        ),
      );
    }
    final options = _unis.where((u) => u.id != 'general' && !_opened.contains(u.id)).toList();
    return PanelCard(
      key: Key('league-reward-$id'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Tebrikler! ${_weekName(r)} ${r['league_name']} liginin ${leagueRankName((r['rank'] as num).toInt())} oldun.',
            style: const TextStyle(fontWeight: FontWeight.w900, color: AppTheme.accentAmber),
          ),
          const SizedBox(height: 6),
          const Text('Ödülün: istediğin bir üniversitenin hazırlık paketi ücretsiz. Paketini seç:'),
          const SizedBox(height: 8),
          DropdownButton<String>(
            key: Key('league-reward-uni-$id'),
            isExpanded: true,
            value: _choice[id],
            hint: Text(options.isEmpty ? 'Açılmamış paket kalmadı' : 'Üniversite seç'),
            items: [
              for (final u in options) DropdownMenuItem(value: u.id, child: Text(u.shortName.isNotEmpty ? u.shortName : u.name)),
            ],
            onChanged: (v) => setState(() => _choice[id] = v!),
          ),
          const SizedBox(height: 8),
          FilledButton.icon(
            key: Key('league-redeem-$id'),
            onPressed: _busy || _choice[id] == null ? null : () => _redeem(id),
            icon: const Icon(Icons.lock_open),
            label: const Text('Paketi aç'),
          ),
        ],
      ),
    );
  }

  Widget _joinForm(Map<String, dynamic> d) => PanelCard(
        key: const Key('league-join'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Lige katılırsan haftalık XP\'n, seçtiğin takma adla ${d['league_name']} liginde görünür. '
              'Adın ve e-postan gösterilmez.',
              style: TextStyle(fontSize: 13, color: PanelColors.muted(context)),
            ),
            const SizedBox(height: 10),
            TextField(
              key: const Key('league-nickname'),
              controller: _nick,
              maxLength: 20,
              decoration: const InputDecoration(labelText: 'Takma ad (3-20 karakter)', border: OutlineInputBorder()),
            ),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Checkbox(
                  key: const Key('league-terms'),
                  value: _terms,
                  onChanged: (v) => setState(() => _terms = v ?? false),
                ),
                Expanded(
                  child: Padding(
                    padding: const EdgeInsets.only(top: 12),
                    child: Wrap(
                      children: [
                        InkWell(
                          onTap: _openTerms,
                          child: const Text('Haftalık Lig Katılım Koşulları',
                              style: TextStyle(color: AppTheme.brandBlue, fontWeight: FontWeight.w700, decoration: TextDecoration.underline)),
                        ),
                        const Text('\'nı okudum, kabul ediyorum.'),
                      ],
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                key: const Key('league-join-button'),
                onPressed: _busy ? null : _join,
                icon: const Icon(Icons.flag),
                label: const Text('Lige katıl'),
              ),
            ),
          ],
        ),
      );

  Widget _table(Map<String, dynamic> d) {
    final rows = ((d['leaderboard'] as List?) ?? const []).whereType<Map>().toList();
    final winners = (d['winners'] as num?)?.toInt() ?? 3;
    return PanelCard(
      key: const Key('league-table'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (rows.isEmpty)
            Text('Bu hafta henüz XP kazanan yok. İlk sen ol!', style: TextStyle(color: PanelColors.muted(context)))
          else
            for (final r in rows)
              Container(
                margin: const EdgeInsets.only(bottom: 4),
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                decoration: BoxDecoration(
                  color: r['me'] == true ? AppTheme.brandBlue.withValues(alpha: 0.12) : null,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Row(
                  children: [
                    SizedBox(
                      width: 28,
                      child: (r['rank'] as num).toInt() <= winners
                          ? const Icon(Icons.emoji_events, size: 18, color: AppTheme.accentAmber)
                          : Text('${r['rank']}', textAlign: TextAlign.center,
                              style: TextStyle(fontWeight: FontWeight.w800, color: PanelColors.muted(context))),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text('${r['nickname']}${r['me'] == true ? ' (sen)' : ''}',
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(fontWeight: r['me'] == true ? FontWeight.w900 : FontWeight.w600)),
                    ),
                    Text('${r['xp']} XP',
                        style: const TextStyle(fontWeight: FontWeight.w900, color: AppTheme.accentAmber)),
                  ],
                ),
              ),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(
                child: Text('Takma adın: ${d['nickname'] ?? ''}',
                    style: TextStyle(fontSize: 12, color: PanelColors.muted(context))),
              ),
              TextButton(onPressed: _busy ? null : _leave, child: const Text('Ligden ayrıl')),
            ],
          ),
        ],
      ),
    );
  }
}
