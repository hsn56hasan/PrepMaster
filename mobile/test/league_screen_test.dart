import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prep_master/models/lesson_path.dart';
import 'package:prep_master/models/university.dart';
import 'package:prep_master/screens/league_screen.dart';

/// Mobil haftalık lig ekranı (web'deki static/js/league.js ile aynı akış). Sunucu sahte.
class FakeLeague {
  final calls = <String>[];
  bool online = true;
  bool joined = false;
  String nickname = '';
  List<Map<String, dynamic>> rewards = [];

  Map<String, dynamic> view() => {
        'week': '2026-W49',
        'start': '2026-11-30',
        'end': '2026-12-06',
        'seconds_left': 3 * 86400 + 5 * 3600,
        'league': 'itu',
        'league_name': 'İTÜ',
        'joined': joined,
        'nickname': joined ? nickname : null,
        'my_rank': joined ? 2 : null,
        'players': joined ? 3 : 2,
        'leaderboard': [
          {'rank': 1, 'nickname': 'Sabahci', 'xp': 60, 'me': false},
          if (joined) {'rank': 2, 'nickname': nickname, 'xp': 55, 'me': true},
          {'rank': joined ? 3 : 2, 'nickname': 'Dinleyici', 'xp': 50, 'me': false},
        ],
        'winners': 3,
        'min_players': 5,
        'xp': {'total': 300, 'week': joined ? 55 : 0, 'today': 10, 'daily_cap': 250},
        'rewards': rewards,
      };

  PathResponse ok() => PathResponse(200, view(), null);

  LeagueApi api() => LeagueApi(
        load: () async {
          calls.add('load');
          return online ? ok() : const PathResponse(0, null, 'Sunucuya bağlanılamadı.');
        },
        join: (n, accept) async {
          calls.add('join $n $accept');
          if (!accept) return const PathResponse(400, null, 'Lige katılmak için katılım koşullarını kabul etmelisin.');
          joined = true;
          nickname = n;
          return ok();
        },
        leave: () async {
          calls.add('leave');
          joined = false;
          return ok();
        },
        redeem: (id, uni) async {
          calls.add('redeem $id $uni');
          rewards = [
            {...rewards.first, 'status': 'redeemed', 'reward_university': uni, 'reward_university_name': 'Boğaziçi'}
          ];
          return const PathResponse(200, {'success': true, 'university_id': 'boun', 'university_name': 'Boğaziçi'}, null);
        },
        universities: () async => [
          University.fromJson({'id': 'general', 'name': 'Genel', 'short_name': 'Genel'}),
          University.fromJson({'id': 'itu', 'name': 'İstanbul Teknik', 'short_name': 'İTÜ'}),
          University.fromJson({'id': 'boun', 'name': 'Boğaziçi Üniversitesi', 'short_name': 'Boğaziçi'}),
          University.fromJson({'id': 'metu', 'name': 'ODTÜ', 'short_name': 'ODTÜ'}),
        ],
        openedPackages: () async => {'itu'},
        refreshUser: () async => calls.add('refreshUser'),
      );
}

void main() {
  Future<FakeLeague> open(WidgetTester t, FakeLeague f) async {
    await t.pumpWidget(MaterialApp(home: LeagueScreen(api: f.api())));
    await t.pumpAndSettle();
    return f;
  }

  test('Yardımcı biçimler', () {
    expect(leagueTimeLeft(3 * 86400 + 5 * 3600), '3 gün 5 saat');
    expect(leagueTimeLeft(2 * 3600 + 15 * 60), '2 saat 15 dakika');
    expect(leagueTimeLeft(20), '1 dakika');
    expect(leagueShortDate('2026-11-30'), '30.11');
    expect(leagueRankName(1), 'birincisi');
    expect(leagueRankName(3), 'üçüncüsü');
    expect(leagueRankName(7), '7. sıradaki');
  });

  testWidgets('Katılmayan öğrenci formu görür; koşulsuz katılım reddedilir, takma ad korunur', (t) async {
    final f = await open(t, FakeLeague());
    expect(find.text('İTÜ ligi'), findsOneWidget);
    expect(find.textContaining('bitmesine 3 gün 5 saat'), findsOneWidget);
    expect(find.byKey(const Key('league-join')), findsOneWidget);

    await t.enterText(find.byKey(const Key('league-nickname')), 'Kelime_Avcisi');
    await t.tap(find.byKey(const Key('league-join-button')));
    await t.pumpAndSettle();
    expect(f.calls.last, 'join Kelime_Avcisi false');
    expect(find.byKey(const Key('league-error')), findsOneWidget);
    expect(find.text('Kelime_Avcisi'), findsOneWidget); // alan temizlenmedi
  });

  testWidgets('Koşullar kabul edilince katılır ve sıralama görünür', (t) async {
    final f = await open(t, FakeLeague());
    await t.enterText(find.byKey(const Key('league-nickname')), 'Kelime_Avcisi');
    await t.tap(find.byKey(const Key('league-terms')));
    await t.pump();
    await t.ensureVisible(find.byKey(const Key('league-join-button')));
    await t.tap(find.byKey(const Key('league-join-button')));
    await t.pumpAndSettle();
    expect(f.calls.last, 'join Kelime_Avcisi true');
    expect(find.byKey(const Key('league-table')), findsOneWidget);
    expect(find.text('Kelime_Avcisi (sen)'), findsOneWidget);
    expect(find.text('2. sıra'), findsOneWidget);
    expect(find.text('Bu hafta 55 XP'), findsOneWidget);
  });

  testWidgets('Onaylı ödülle seçilen paket açılır; açık paketler listede yok', (t) async {
    final f = FakeLeague()
      ..joined = true
      ..nickname = 'Kelime_Avcisi'
      ..rewards = [
        {'id': 7, 'week': '2026-W48', 'week_start': '2026-11-23', 'week_end': '2026-11-29', 'league': 'itu',
         'league_name': 'İTÜ', 'rank': 1, 'xp': 180, 'status': 'approved'}
      ];
    await open(t, f);
    expect(find.textContaining('23.11 - 29.11 haftası İTÜ liginin birincisi oldun'), findsOneWidget);
    final redeem = find.byKey(const Key('league-redeem-7'));
    expect(t.widget<FilledButton>(redeem).onPressed, isNull); // seçim yokken kapalı

    await t.tap(find.byKey(const Key('league-reward-uni-7')));
    await t.pumpAndSettle();
    expect(find.text('İTÜ').hitTestable(), findsNothing); // açık paket seçenek değil
    expect(find.text('Genel').hitTestable(), findsNothing);
    await t.tap(find.text('Boğaziçi').last);
    await t.pumpAndSettle();
    await t.tap(redeem);
    await t.pumpAndSettle();
    expect(f.calls, containsAllInOrder(['redeem 7 boun', 'refreshUser', 'load']));
    expect(find.textContaining('ödülünle Boğaziçi paketi açıldı'), findsOneWidget);
  });

  testWidgets('Bağlantı yoksa uyarı ve tekrar dene', (t) async {
    final f = FakeLeague()..online = false;
    await open(t, f);
    expect(find.byKey(const Key('league-offline')), findsOneWidget);
    f.online = true;
    await t.tap(find.text('Tekrar dene'));
    await t.pumpAndSettle();
    expect(find.byKey(const Key('league-header')), findsOneWidget);
  });

  testWidgets('Ligden ayrılma onay ister', (t) async {
    final f = FakeLeague()
      ..joined = true
      ..nickname = 'Kelime_Avcisi';
    await open(t, f);
    await t.ensureVisible(find.text('Ligden ayrıl'));
    await t.tap(find.text('Ligden ayrıl'));
    await t.pumpAndSettle();
    await t.tap(find.text('Vazgeç'));
    await t.pumpAndSettle();
    expect(f.calls.contains('leave'), isFalse);
    await t.tap(find.text('Ligden ayrıl'));
    await t.pumpAndSettle();
    await t.tap(find.text('Ayrıl'));
    await t.pumpAndSettle();
    expect(f.calls.last, 'leave');
    expect(find.byKey(const Key('league-join')), findsOneWidget);
  });
}
