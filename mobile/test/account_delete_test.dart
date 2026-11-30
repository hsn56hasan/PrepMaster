import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prep_master/widgets/delete_account_dialog.dart';

/// "Hesabımı sil" penceresi: şifre ve onay olmadan sunucuya istek gitmez; sunucu hatası pencerede gösterilir;
/// başarıda pencere true ile kapanır.
void main() {
  Future<List<String>> openDialog(
    WidgetTester tester,
    Map<String, dynamic> Function(String) reply,
    void Function(bool) onClosed,
  ) async {
    final calls = <String>[];
    await tester.pumpWidget(MaterialApp(
      home: Builder(
        builder: (context) => Scaffold(
          body: Center(
            child: ElevatedButton(
              onPressed: () async {
                final ok = await showDeleteAccountDialog(context, onDelete: (pw) async {
                  calls.add(pw);
                  return reply(pw);
                });
                onClosed(ok);
              },
              child: const Text('aç'),
            ),
          ),
        ),
      ),
    ));
    await tester.tap(find.text('aç'));
    await tester.pumpAndSettle();
    return calls;
  }

  testWidgets('Şifre ve onay olmadan istek gönderilmez', (tester) async {
    final calls = await openDialog(tester, (_) => {'success': true}, (_) {});
    await tester.tap(find.byKey(const Key('delete_account_submit')));
    await tester.pump();
    expect(find.text('Şifreni gir.'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('delete_account_password')), 'Parola123!');
    await tester.tap(find.byKey(const Key('delete_account_submit')));
    await tester.pump();
    expect(find.text('Silme işlemini onaylamak için kutuyu işaretle.'), findsOneWidget);
    expect(calls, isEmpty);
  });

  testWidgets('Sunucu hatası pencerede gösterilir, pencere açık kalır', (tester) async {
    final calls = await openDialog(tester, (_) => {'success': false, 'message': 'Şifre hatalı. Hesabınız silinmedi.'}, (_) {});
    await tester.enterText(find.byKey(const Key('delete_account_password')), 'yanlis');
    await tester.tap(find.byKey(const Key('delete_account_confirm')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('delete_account_submit')));
    await tester.pumpAndSettle();
    expect(calls, ['yanlis']);
    expect(find.text('Şifre hatalı. Hesabınız silinmedi.'), findsOneWidget);
    expect(find.byKey(const Key('delete_account_dialog')), findsOneWidget);
  });

  testWidgets('Başarıda pencere true ile kapanır', (tester) async {
    bool? closedWith;
    await openDialog(tester, (_) => {'success': true}, (v) => closedWith = v);
    await tester.enterText(find.byKey(const Key('delete_account_password')), 'Parola123!');
    await tester.tap(find.byKey(const Key('delete_account_confirm')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('delete_account_submit')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('delete_account_dialog')), findsNothing);
    expect(closedWith, isTrue);
  });
}
