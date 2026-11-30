import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// Hesabı kalıcı olarak silme penceresi. Şifre girilmeden ve onay kutusu işaretlenmeden
/// [onDelete] çağrılmaz. [onDelete] sunucu yanıtını `{'success': bool, 'message': String?}` olarak döner.
Future<bool> showDeleteAccountDialog(
  BuildContext context, {
  required Future<Map<String, dynamic>> Function(String password) onDelete,
}) async {
  final result = await showDialog<bool>(
    context: context,
    builder: (_) => _DeleteAccountDialog(onDelete: onDelete),
  );
  return result == true;
}

class _DeleteAccountDialog extends StatefulWidget {
  const _DeleteAccountDialog({required this.onDelete});

  final Future<Map<String, dynamic>> Function(String password) onDelete;

  @override
  State<_DeleteAccountDialog> createState() => _DeleteAccountDialogState();
}

class _DeleteAccountDialogState extends State<_DeleteAccountDialog> {
  final _passCtrl = TextEditingController();
  bool _confirmed = false;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _passCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_passCtrl.text.isEmpty) {
      setState(() => _error = 'Şifreni gir.');
      return;
    }
    if (!_confirmed) {
      setState(() => _error = 'Silme işlemini onaylamak için kutuyu işaretle.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    final res = await widget.onDelete(_passCtrl.text);
    if (!mounted) return;
    if (res['success'] == true) {
      Navigator.of(context).pop(true);
    } else {
      setState(() {
        _busy = false;
        _error = (res['message'] ?? 'Hesap silinemedi.').toString();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      key: const Key('delete_account_dialog'),
      title: const Text('Hesabını sil'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Hesabın, denemelerin, Hata Kasası, kelime ve Konu Yolu ilerlemen kalıcı olarak silinir. '
              'Satın aldığın paketler de kapanır. Yasal saklama yükümlülüğü olan ödeme ve onay kayıtları '
              "Aydınlatma Metni'ndeki süre boyunca saklanır. Bu işlem geri alınamaz.",
              style: TextStyle(fontSize: 12, height: 1.4),
            ),
            const SizedBox(height: 12),
            TextField(
              key: const Key('delete_account_password'),
              controller: _passCtrl,
              obscureText: true,
              enabled: !_busy,
              decoration: const InputDecoration(labelText: 'Şifren', border: OutlineInputBorder()),
            ),
            CheckboxListTile(
              key: const Key('delete_account_confirm'),
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              value: _confirmed,
              onChanged: _busy ? null : (v) => setState(() => _confirmed = v ?? false),
              title: const Text(
                'Hesabımın ve verilerimin kalıcı olarak silineceğini anlıyorum.',
                style: TextStyle(fontSize: 12),
              ),
            ),
            if (_error != null)
              Text(
                _error!,
                key: const Key('delete_account_error'),
                style: TextStyle(color: Colors.red.shade700, fontSize: 12, fontWeight: FontWeight.w600),
              ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(false),
          child: const Text('Vazgeç'),
        ),
        ElevatedButton(
          key: const Key('delete_account_submit'),
          style: ElevatedButton.styleFrom(backgroundColor: AppTheme.accentRose, foregroundColor: Colors.white),
          onPressed: _busy ? null : _submit,
          child: Text(_busy ? 'Siliniyor...' : 'Kalıcı olarak sil'),
        ),
      ],
    );
  }
}
