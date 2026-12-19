import io
import json
import threading
import unicodedata
import uuid as _uuid
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Query, Request, Depends, status, UploadFile, File, Form, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exception_handlers import http_exception_handler as _default_http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from pydantic import BaseModel, Field, field_validator

import sys
from pathlib import Path

# Add backend directory to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from database import (
    init_db, get_profile, update_profile, 
    save_exam_attempt, get_exam_history, 
    set_vocab_status, get_vocab_progress,
    record_mistake, resolve_mistake, delete_mistake,
    get_mistakes, get_mistake_count,
    record_question_answers, get_question_progress, get_today_activity,
    daily_targets_for, get_daily_activity, save_placement_result, get_placement_result,
    record_lesson_result, get_lesson_progress,
    record_consents, get_consent_state,
    bulk_upsert_mistakes, bulk_upsert_vocab_progress, bulk_resolve_mistakes,
    create_user, authenticate_user, verify_student, get_verification_status,
    create_student_otp, verify_student_otp,
    verify_student_by_document, unlock_university_membership, check_university_access,
    create_3ds_session, verify_3ds_code, generate_gib_receipt,
    upsert_google_user, request_password_reset, confirm_password_reset, user_exists_with_email,
    create_paytr_order, get_paytr_order, finish_paytr_order,
    record_study_day,
    save_listening_notes, get_listening_notes,
    create_path_session, get_path_session, update_path_session, prune_path_sessions,
    create_exam_session, get_exam_session, finish_exam_session, prune_exam_sessions,
    create_writing_evaluation, get_writing_evaluation, consume_writing_evaluation,
    mark_writing_evaluation_started, has_pending_writing_evaluation,
    writing_evaluations_started_since,
    finish_writing_evaluation, fail_writing_evaluation, fail_pending_writing_evaluations,
    prune_writing_evaluations, writing_evaluation_counts,
    create_speaking_session, get_speaking_session, append_speaking_turns,
    start_speaking_scoring, finish_speaking_session, fail_speaking_session,
    fail_pending_speaking_sessions, prune_speaking_sessions, speaking_session_counts,
    admin_list_students, admin_update_student_access,
    admin_reset_student_password, admin_delete_student,
    create_support_ticket, list_support_tickets
)
try:
    import lesson_exercises
except ImportError:  # paket olarak çalıştırıldığında
    from backend import lesson_exercises
from admin_db import (
    init_admin_tables, log_admin_action, list_audit_log, admin_overview, admin_list_orders,
    admin_list_tickets, admin_update_ticket, admin_student_detail, admin_students_export_rows,
    admin_marketing_consents, admin_consent_summary, admin_delete_user_everywhere,
    get_setting, set_setting, list_question_overrides, save_question_override, apply_question_overrides,
    list_content_items, get_content_item, save_content_item, delete_content_item, merge_content_items,
    TICKET_STATUSES,
)
from lesson_path import LessonPath, LEVELS as PATH_LEVELS
from document_scanner import (
    scan_student_document, extract_text_from_bytes, SAMPLE_DOCUMENTS
)
from email_service import (
    email_configured,
    get_email_status,
    send_email_verbose,
    get_email_budget,
    send_password_reset_email,
    send_student_otp_email,
    send_welcome_email,
    send_support_ticket_notification,
    send_support_ticket_receipt,
    send_access_granted_email,
    send_verification_email,
    send_account_deleted_email,
    send_admin_alert_email,
)
import league as league_mod
import full_exam
import evren
import konusma
from league import (
    award_lesson_xp,
    award_xp,
    init_league_tables,
)
from ai_quota import (
    consume as consume_ai_quota,
    get_usage as get_ai_usage,
    init_quota_tables,
    limit_message as ai_limit_message,
)
from monitoring import (
    init_monitoring_tables, record_error, list_errors, resolve_error, error_summary, send_error_alert,
    app_version, STARTED_AT, database_ok, scrub as _scrub,
)
from account import (
    create_email_verification, confirm_email_verification, delete_own_account, EMAIL_VERIFY_HOURS, user_exists,
)
from paytr_service import (
    generate_paytr_iframe_token, verify_paytr_callback_hash, parse_merchant_oid,
    is_paytr_live_configured
)
from seo_pages import (
    DEFAULT_PUBLIC_URL,
    resolve_site_url,
    get_google_verification_meta,
    build_robots_txt,
    build_sitemap_xml,
    build_llms_txt,
    compute_counts_by_uni,
    render_exams_hub_html,
    render_university_seo_html,
)

from security import (
    get_client_ip,
    SecurityHeadersMiddleware,
    DoSProtectionMiddleware,
    IS_PRODUCTION,
    ALLOWED_ORIGINS,
    rate_limiter,
    enforce_rate_limit,
    rate_limit_otp_request,
    rate_limit_otp_verify,
    rate_limit_login,
    rate_limit_register,
    rate_limit_ai_writing,
    rate_limit_ai_writing_status,
    rate_limit_ai_speaking,
    rate_limit_speaking_turn,
    rate_limit_general,
    sanitize_text,
    get_client_ip,
    create_session_token,
    verify_session_token,
    get_current_user_from_request,
    require_current_user,
    set_user_exists_check,
    DEMO_MODE,
)
import os
import httpx

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
MEMBERSHIP_PRICE_TRY = 50.0

# E-posta/SMS altyapısı olmadığı için bu kodlar yalnızca DEMO_MODE'da yanıtta döner.
# Aksi halde başkasının e-postasıyla kod isteyip yanıttan okumak hesabı ele geçirmeye yeterdi.
_SECRET_CODE_FIELDS = ("otp_code", "reset_code", "reset_code_sandbox", "demo_code", "sms_code", "sms_code_sandbox")


def _hide_codes(res: Dict[str, Any]) -> Dict[str, Any]:
    if DEMO_MODE:
        return res
    return {k: v for k, v in res.items() if k not in _SECRET_CODE_FIELDS}


# --- Cevap anahtarı sızıntısına karşı ---
# Kural: soruyu DAĞITAN uçlar cevap anahtarını göndermez; cevabı DEĞERLENDİREN uçlar
# (/api/exam/submit, /api/practice/answer, /api/listening/answer) öğrenci cevabını
# verdikten SONRA döndürmeye devam eder. Meşru açıklama ihtiyacı böyle karşılanır.
# Ayıklama HER ZAMAN kopya üzerinde yapılır: _all_question_map ile questions_data aynı
# sözlük nesnelerini paylaşır, yerinde silme sunucunun kendi puanlamasını bozar.
# accepted_answers / correct_pairs: BUEPT okuma görevlerinin cevap anahtarı alanları.
# Mevcut 11.861 çoktan seçmeli kayıtta bu alanlar hiç olmadığı için davranış değişmez.
_ANSWER_FIELDS = ("correct_answer", "explanation_tr", "explanation_en",
                  "accepted_answers", "correct_pairs")
_MODEL_ANSWER_FIELDS = ("model_essay", "annotated_strengths", "model_band_score", "model_answer_transcript")


def _public_question(q: Dict[str, Any]) -> Dict[str, Any]:
    """Soruyu cevap anahtarı ve çözümü olmadan kopyalar."""
    if not isinstance(q, dict):
        return q
    return {k: v for k, v in q.items() if k not in _ANSWER_FIELDS}


def _public_listening_track(track: Any, keep_audio_script: bool = True) -> Any:
    """Dinleme parçasını, sorularının anahtarı olmadan kopyalar.

    audio_script bir cevap anahtarı DEĞİL, sesin kendisidir: parçaların yalnızca
    birkaçının mp3'ü var, gerisi tarayıcıda bu metinden seslendiriliyor. Bu yüzden
    yalnızca hiçbir istemcinin okumadığı yerlerde (deneme paketi) düşürülür.
    """
    if not isinstance(track, dict):
        return track
    out = {k: v for k, v in track.items() if k != "questions"}
    if not keep_audio_script:
        out.pop("audio_script", None)
    out["questions"] = [_public_question(q) for q in track.get("questions", [])]
    return out


def _public_prompt(item: Any) -> Any:
    """Yazma/konuşma görevini model cevabı olmadan kopyalar."""
    if not isinstance(item, dict):
        return item
    return {k: v for k, v in item.items() if k not in _MODEL_ANSWER_FIELDS}


_AYIKLAMA_ASGARI_MOBIL = (2, 4, 0)


def _surum_demeti(s: Any):
    try:
        parcalar = [int(p) for p in re.split(r"[.\-+]", str(s))[:3] if p != ""]
        if not parcalar:
            return None
        while len(parcalar) < 3:
            parcalar.append(0)
        return tuple(parcalar[:3])
    except Exception:
        return None


def _anahtar_ayiklanmali(request: Request) -> bool:
    """Cevap anahtarının yanıttan düşüp düşmeyeceğini söyler (sürüm kapısı).

    - `X-Client: web` → tarayıcı. Puanlamayı sunucu yapıyor, anahtara ihtiyacı yok.
    - `X-Client-Version >= 2.4.0` → yeni mobil sürüm, aynı şekilde.
    - Başlık YOKSA → mobil 2.3.1 olabilir. O sürüm sınav ve dinleme puanını KENDİ
      hesaplıyor; anahtar kesilirse her cevabı yanlış sayar ve bu hiçbir testte
      görünmez. Bu yüzden eski yanıt korunur.

    DÜRÜST SINIR: başlık taklit edilebilir, yani bu bir erişim kontrolü DEĞİL.
    Tarayıcı konsolu yolunu kapatır; anahtar APK içindeki varlıklarda zaten açıkta.
    Gerçek çözüm, puanlamanın tamamının sunucuya taşınması (devam ediyor).
    """
    try:
        if (request.headers.get("x-client") or "").strip().lower() == "web":
            return True
        surum = _surum_demeti(request.headers.get("x-client-version"))
        return bool(surum and surum >= _AYIKLAMA_ASGARI_MOBIL)
    except Exception:
        return False


def _public_reading_task(task: Any) -> Any:
    """Okuma görevini alt sorularının cevap anahtarı olmadan kopyalar.

    passage, instruction ve choices KALIR (ekranda gerekli); accepted_answers,
    correct_answer ve açıklamalar düşer.
    """
    if not isinstance(task, dict):
        return task
    out = {k: v for k, v in task.items() if k != "questions"}
    out["questions"] = [_public_question(sq) for sq in task.get("questions", [])]
    return out


def _require_demo(feature: str):
    if not DEMO_MODE:
        raise HTTPException(
            status_code=503,
            detail=f"{feature} henüz gerçek altyapıya bağlanmadı; yalnızca geliştirme (DEMO_MODE) ortamında çalışır."
        )


def _listening_question_map() -> Dict[str, Dict[str, Any]]:
    """
    Dinleme sorularını Hata Kasası ve sınav motorunun anladığı soru biçimine çevirir.
    Ses olmadan da çözülebilsin diye dinleme metni (transkript) sorunun başına eklenir.
    """
    out: Dict[str, Dict[str, Any]] = {}
    for track in listening_data:
        for lq in track.get("questions", []):
            out[lq["id"]] = {
                "id": lq["id"],
                "university_id": track.get("university_id", "general"),
                "level": track.get("level", "B2"),
                "category": "Listening",
                "question": f"[Dinleme: {track.get('title', '')}]\n\n{track.get('audio_script', '')}\n\n{lq['question']}",
                "options": lq["options"],
                "correct_answer": lq["correct_answer"],
                "explanation_tr": lq.get("explanation_tr", ""),
                "explanation_en": lq.get("explanation_en", ""),
                "source": "listening",
                "track_id": track.get("id"),
            }
    return out


def _reading_task_question_map() -> Dict[str, Dict[str, Any]]:
    """BUEPT okuma görevlerinin alt sorularını soru biçimine çevirir.

    Eşleştirme görevinde HER ÇİFT ayrı bir sorudur. Böylece kısmi puan, Hata Kasası
    ve ilerleme kaydı ayrı bir mekanizma yazılmadan kendiliğinden doğru çalışır
    (mistake_vault ve question_progress question_id başına tek satır tutuyor).
    """
    out: Dict[str, Dict[str, Any]] = {}
    for task in reading_tasks_data:
        for sq in task.get("questions", []):
            kayit = {
                "id": sq["id"],
                "university_id": task.get("university_id", "general"),
                "level": task.get("level", "B2"),
                "category": task.get("category", "Reading Task"),
                "question": sq.get("question", ""),
                "question_type": sq.get("question_type", task.get("task_type", "short_answer")),
                "correct_answer": sq.get("correct_answer"),
                "explanation_tr": sq.get("explanation_tr", ""),
                "source": "reading_task",
                "task_id": task.get("id"),
            }
            if sq.get("accepted_answers"):
                kayit["accepted_answers"] = sq["accepted_answers"]
            if sq.get("max_words"):
                kayit["max_words"] = sq["max_words"]
            if "ignore_articles" in sq:
                kayit["ignore_articles"] = sq["ignore_articles"]
            out[sq["id"]] = kayit
    return out


def _all_question_map() -> Dict[str, Dict[str, Any]]:
    q_map = {q["id"]: q for q in questions_data}
    q_map.update(_listening_question_map())
    q_map.update(_reading_task_question_map())
    return q_map


_BOSLUK_RE = re.compile(r"\s+")
_KENAR_NOKTALAMA_RE = re.compile(r"^[^\w]+|[^\w]+$", re.UNICODE)
_ARTIKEL_RE = re.compile(r"^(a|an|the)\s+")


def _normalize_short_answer(metin: str, ignore_articles: bool = True) -> str:
    """Kısa cevabı karşılaştırılabilir hale getirir.

    Sadece .strip() yetmez: 'over  fishing' ile 'over fishing' aynı cevaptır.
    ALT DİZE eşleşmesi BİLEREK yapılmaz; yoksa bütün adayları içeren tek bir
    paragraf gönderen öğrenci her soruyu kazanır.
    """
    s = unicodedata.normalize("NFKC", str(metin or ""))
    s = s.replace("’", "'").replace("ʼ", "'").replace("‘", "'")
    s = _BOSLUK_RE.sub(" ", s).strip().casefold()
    s = _KENAR_NOKTALAMA_RE.sub("", s)
    if ignore_articles:
        s = _ARTIKEL_RE.sub("", s)
    return s.strip()


def _short_answer_dogru_mu(question: Dict[str, Any], chosen: str) -> bool:
    ignore_articles = bool(question.get("ignore_articles", True))
    verilen = _normalize_short_answer(chosen, ignore_articles)
    if not verilen:
        return False
    verilen_sikisik = verilen.replace("-", "").replace(" ", "")

    adaylar = []
    for kabul in question.get("accepted_answers") or []:
        if isinstance(kabul, dict):
            if kabul.get("text"):
                adaylar.append(kabul["text"])
            adaylar.extend(kabul.get("variants") or [])
        elif isinstance(kabul, str):
            adaylar.append(kabul)
    if not adaylar and question.get("correct_answer"):
        adaylar.append(question["correct_answer"])

    for aday in adaylar:
        hedef = _normalize_short_answer(aday, ignore_articles)
        if verilen == hedef:
            return True
        # 'over-fishing' = 'over fishing' = 'overfishing'
        if verilen_sikisik and verilen_sikisik == hedef.replace("-", "").replace(" ", ""):
            return True
    return False


def check_answer(question: Dict[str, Any], chosen: Optional[str]) -> bool:
    """Verilen cevabın doğru olup olmadığını söyleyen TEK yer.

    Dinleme, sınav, alıştırma ve okuma görevi uçları bu fonksiyonu kullanır; böylece
    uçlarda farklı davranan ayrı karşılaştırmalar oluşmaz. Tip ayrımı da buraya girer,
    uçlara dağıtılmaz.

    - question_type yok veya 'multiple_choice': eski davranış BİREBİR korunur. Veride
      hiçbir çoktan seçmeli kayıtta bu alan olmadığı için varsayılan geriye dönük güvenli.
    - 'short_answer': serbest metin, normalleştirilmiş karşılaştırma + accepted_answers.
    - 'matching': seçilen anahtar ile doğru anahtarın karşılaştırması (harf duyarsız).
    """
    if chosen is None:
        return False
    tip = question.get("question_type") or "multiple_choice"

    if tip == "short_answer":
        return _short_answer_dogru_mu(question, chosen)

    correct = question.get("correct_answer")
    if correct is None:
        return False
    return str(chosen).strip().upper() == str(correct).strip().upper()


def _current_user_id(request: Request) -> int:
    """Oturumu zorunlu kılar ve kullanıcının hala var olduğunu doğrular."""
    uid = require_current_user(request)["user_id"]
    if not get_profile(uid):
        raise HTTPException(status_code=401, detail="Hesap bulunamadı. Lütfen tekrar giriş yapın.")
    return uid


def _record_study(request: Request) -> None:
    """Giriş yapmış öğrencinin çalışma gününü seriye işler (girişsiz istekte bir şey yapmaz)."""
    token_user = get_current_user_from_request(request)
    if token_user:
        record_study_day(token_user["user_id"])


def _has_access(token_user: Optional[Dict[str, Any]], university_id: str) -> bool:
    """Giriş yapmamış kullanıcı yalnızca genel içeriği görür; kimlik her zaman token'dan gelir."""
    if not university_id or university_id in ("general", "all"):
        return True
    if not token_user:
        return False
    return check_university_access(token_user["user_id"], university_id)

def _filter_accessible(token_user: Optional[Dict[str, Any]], items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Kilitli üniversitelerin içeriğini listeden çıkarır (üniversite başına bir kez sorgular)."""
    cache: Dict[str, bool] = {}
    out = []
    for item in items:
        uni = item.get("university_id") or "general"
        if uni not in cache:
            cache[uni] = _has_access(token_user, uni)
        if cache[uni]:
            out.append(item)
    return out


def _require_item_access(request: Request, item: Dict[str, Any]) -> None:
    uni = item.get("university_id") or "general"
    if not _has_access(get_current_user_from_request(request), uni):
        raise HTTPException(status_code=403, detail={
            "error": "membership_required",
            "message": f"{uni.upper()} içeriği için üyelik gereklidir.",
            "university_id": uni,
            "price_try": MEMBERSHIP_PRICE_TRY,
        })

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="PrepKampüs API", version="1.2.0")

# Security Headers (CSP, HSTS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, etc.)
app.add_middleware(SecurityHeadersMiddleware)

# Controlled CORS configuration (Restricted origins, credentials protection, explicit methods & headers)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With", "Accept", "Origin"],
    expose_headers=["Retry-After"]
)

# Asıl alan adına yönlendirme (CANONICAL_HOST=prepkampus.com verilince açılır).
# Eski Railway adresi, www ve diğer alan adlarından gelen SAYFA isteklerini kalıcı olarak asıl
# adrese taşır; arama motoru aynı sitenin iki kopyasını görmez. /api/ istekleri (eski APK'lar,
# PayTR bildirimi) ve APK indirmesi YÖNLENDİRİLMEZ; yerel ve sağlık kontrolü istekleri etkilenmez.
CANONICAL_HOST = os.getenv("CANONICAL_HOST", "").strip().lower().removeprefix("https://").rstrip("/")


@app.middleware("http")
async def canonical_host_redirect(request: Request, call_next):
    if CANONICAL_HOST and request.method in ("GET", "HEAD"):
        host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "")
        host = host.split(",")[0].strip().lower().split(":")[0]
        path = request.url.path
        local = host in ("", "localhost", "127.0.0.1", "testserver") or host.startswith("192.168.")
        if (not local and host != CANONICAL_HOST and not path.startswith(("/api/", "/static/downloads/"))):
            query = request.url.query
            target = f"https://{CANONICAL_HOST}{path}" + (f"?{query}" if query else "")
            return RedirectResponse(target, status_code=301)
    return await call_next(request)


# Sondaki eğik çizgi: Starlette'in kendi 307 yönlendirmesi vekil arkasında "http://" adresi
# üretiyordu. Arama sayfalarında göreli ve kalıcı (301) yönlendirme veriyoruz.
_SEO_SLASH_PATHS = re.compile(r"/(sinavlar|kvkk|destek|universite/[a-z0-9_]+)/")


@app.middleware("http")
async def seo_trailing_slash_redirect(request: Request, call_next):
    path = request.url.path
    if request.method in ("GET", "HEAD") and _SEO_SLASH_PATHS.fullmatch(path):
        query = request.url.query
        return RedirectResponse(path[:-1] + (f"?{query}" if query else ""), status_code=301)
    return await call_next(request)


# Statik dosya önbelleği: sürüm parametreli (?v=) dosyalar 30 gün, sürümsüz görsel/yazı tipi/3B dosyaları
# 1 gün tarayıcıda kalır (ETag zaten var, süre dolunca 304 ile ucuz doğrulanır). Bir dosyayı değiştirirsen
# index.html'deki ?v= numarasını artır. APK/indirme ve ses dosyaları ve yönetim sayfası etkilenmez.
_CACHE_LONG = "public, max-age=2592000"
_CACHE_DAY = "public, max-age=86400"
_DAY_EXT = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".woff2", ".glb")


@app.middleware("http")
async def static_cache_headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if (request.method in ("GET", "HEAD") and response.status_code == 200 and path.startswith("/static/")
            and not path.startswith(("/static/downloads/", "/static/audio/")) and path != "/static/admin.html"
            and "cache-control" not in response.headers):
        if "v" in request.query_params:
            response.headers["Cache-Control"] = _CACHE_LONG
        elif path.lower().endswith(_DAY_EXT):
            response.headers["Cache-Control"] = _CACHE_DAY
    return response


# Sayfa gezintisinde (tarayıcı, Accept: text/html) olmayan adres: markalı 404 sayfası. Durum kodu 404 kalır,
# sayfa noindex. API ve makine istekleri (Accept: */* ya da JSON) eskisi gibi JSON {"detail": ...} alır.
_NOT_FOUND_HTML = """<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>Sayfa bulunamadı | PrepKampüs</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;font-family:system-ui,sans-serif;background:#f7f5ef;color:#1d2a24;text-align:center;padding:24px}
main{max-width:460px}h1{font-size:1.6rem;margin:0 0 8px}p{margin:0 0 20px;line-height:1.5;color:#4a5a52}
a{display:inline-block;margin:4px;padding:10px 18px;border-radius:10px;background:#1d4d3a;color:#fff;text-decoration:none;font-weight:600}
a.alt{background:transparent;color:#1d4d3a;border:1px solid #1d4d3a}</style></head>
<body><main><h1>Aradığın sayfa bulunamadı</h1>
<p>Adres değişmiş ya da yanlış yazılmış olabilir. Ana sayfadan ya da sınav listesinden devam edebilirsin.</p>
<a href="/">Ana sayfa</a><a class="alt" href="/sinavlar">Sınavlar</a></main></body></html>"""


@app.exception_handler(StarletteHTTPException)
async def http_exception_with_404_page(request: Request, exc: StarletteHTTPException):
    if (exc.status_code == 404 and request.method in ("GET", "HEAD")
            and not request.url.path.startswith("/api/")
            and "text/html" in request.headers.get("accept", "")):
        return HTMLResponse(_NOT_FOUND_HTML, status_code=404, headers={"X-Robots-Tag": "noindex"})
    return await _default_http_exception_handler(request, exc)


# DoS / flood koruması: en dışta çalışır, kötüye kullanan istek uygulamaya hiç ulaşmaz
app.add_middleware(DoSProtectionMiddleware)

# ---------------- Hata takibi ----------------
import logging as _logging
import traceback as _traceback

_logging.basicConfig(level=_logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
_mon_log = _logging.getLogger("prepmaster.errors")


class _ScrubLogFilter(_logging.Filter):
    """Starlette hatayı işledikten sonra yeniden fırlatır ve uvicorn ham traceback'i loga yazar.
    Bu filtre log satırını ve traceback'i şifre/belirteç/e-posta ayıklanmış metne çevirir."""

    def filter(self, record: _logging.LogRecord) -> bool:
        try:
            if record.exc_info:
                record.exc_text = _scrub(_logging.Formatter().formatException(record.exc_info), 20000)
                record.exc_info = None
            record.msg = _scrub(record.getMessage(), 5000)
            record.args = ()
        except Exception:
            pass
        return True


for _name in ("uvicorn.error", "prepmaster.errors"):
    _logging.getLogger(_name).addFilter(_ScrubLogFilter())


def _alert_admin(subject: str, text: str) -> None:
    if email_configured():
        send_admin_alert_email(subject, text)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Beklenmeyen her sunucu hatası: kaydedilir, yeni hata ise yöneticiye bildirilir; öğrenciye ayrıntı gösterilmez."""
    tb = "".join(_traceback.format_exception(type(exc), exc, exc.__traceback__))
    frames = _traceback.extract_tb(exc.__traceback__)
    location = ""
    for fr in reversed(frames):
        if "PrepMaster" in fr.filename or "backend" in fr.filename:
            location = f"{Path(fr.filename).name}:{fr.lineno} {fr.name}"
            break
    message = f"{type(exc).__name__}: {exc}"
    # Sunucu loguna (Railway) da yalnızca ayıklanmış mesaj yazılır: şifre, belirteç, e-posta sızmasın.
    _mon_log.error("Beklenmeyen hata %s %s: %s", request.method, request.url.path, _scrub(message, 500))
    error_id = None
    try:
        token_user = get_current_user_from_request(request)
    except Exception:
        token_user = None
    try:
        event = record_error(
            "server", message, tb, location=location or request.url.path,
            path=f"{request.method} {request.url.path}",
            user_id=(token_user or {}).get("user_id"), user_agent=request.headers.get("user-agent", ""),
            version=app_version(),
        )
        error_id = event["id"]
        send_error_alert(event, "server", message, location, _alert_admin)
    except Exception:
        _mon_log.exception("Hata kaydı yazılamadı")
    return JSONResponse(
        status_code=500,
        content={"detail": "Beklenmeyen bir hata oluştu. Ekibimize bildirildi, lütfen biraz sonra tekrar deneyin.",
                 "error_id": error_id},
    )

# Load JSON datasets
def load_json(filename: str):
    file_path = DATA_DIR / filename
    if not file_path.exists():
        return []
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

init_admin_tables()
init_monitoring_tables()
init_quota_tables()
init_league_tables()
# Silinen hesabın oturum belirteci her uçta reddedilsin (security.require_current_user bu kontrolü çağırır).
set_user_exists_check(user_exists)


def rebuild_questions_data() -> None:
    """Öğrencilere sunulan soru listesi = ham soru bankası + yöneticinin gizleme/düzeltmeleri + panelden eklenenler."""
    global questions_data
    questions_data = merge_content_items(
        apply_question_overrides(questions_raw, list_question_overrides()), "question")


def rebuild_reading_tasks_data() -> None:
    """Okuma görevleri = data/reading_tasks.json + panelden eklenenler."""
    global reading_tasks_data
    reading_tasks_data = merge_content_items(reading_tasks_raw, "reading_task")


universities_data = load_json("universities.json")
questions_raw = load_json("questions.json")
questions_data = []
rebuild_questions_data()
vocabulary_data = load_json("vocabulary.json")
writing_guides_data = load_json("writing_guides.json")
listening_data = load_json("listening.json")
speaking_data = load_json("speaking.json")
# BUEPT tarzı okuma görevleri (kısa cevap ve eşleştirme). Çoktan seçmeli olmadıkları için
# questions.json'a KONMAZ: o dosyayı okuyan deneme paketi, yönetici paneli ve mobil 2.3.1
# her kaydın options taşıdığını varsayıyor.
reading_tasks_raw = load_json("reading_tasks.json")
reading_tasks_data = []
rebuild_reading_tasks_data()
lesson_path = LessonPath.load(DATA_DIR / "lessons.json")

@app.on_event("startup")
def startup_event():
    global universities_data, questions_raw, vocabulary_data, writing_guides_data, listening_data, speaking_data
    global reading_tasks_raw
    init_db()
    init_admin_tables()
    init_monitoring_tables()
    init_quota_tables()
    init_league_tables()
    universities_data = load_json("universities.json")
    questions_raw = load_json("questions.json")
    rebuild_questions_data()
    vocabulary_data = load_json("vocabulary.json")
    writing_guides_data = load_json("writing_guides.json")
    listening_data = load_json("listening.json")
    speaking_data = load_json("speaking.json")
    reading_tasks_raw = load_json("reading_tasks.json")
    rebuild_reading_tasks_data()
    global lesson_path
    lesson_path = LessonPath.load(DATA_DIR / "lessons.json")
    init_db()
    # Önceki süreçte yarım kalan yazma değerlendirmeleri: kompozisyon metni saklanmadığı için
    # kurtarılamazlar, bu yüzden sonsuza kadar 'pending' kalmasınlar. Satırdaki kural tabanlı puan
    # geçerli kalır; yalnızca durum düşer.
    try:
        kalan = fail_pending_writing_evaluations()
        if kalan:
            _mon_log.warning("Yeniden başlatmada %s yarım yazma değerlendirmesi kapatıldı", kalan)
    except Exception:
        _mon_log.exception("Yarım yazma değerlendirmeleri kapatılamadı")
    # Konuşma oturumları: yalnızca PUANLANIRKEN yarım kalanlar kapatılır. 'active' oturumlara
    # dokunulmaz, çünkü öğrenci konuşmanın ortasında sunucu yeniden başlarsa dönüp devam
    # edebilmeli.
    try:
        kalan = fail_pending_speaking_sessions()
        if kalan:
            _mon_log.warning("Yeniden başlatmada %s yarım konuşma puanlaması kapatıldı", kalan)
    except Exception:
        _mon_log.exception("Yarım konuşma puanlamaları kapatılamadı")
    # Günde bir otomatik veritabanı yedeği (veritabanının yanındaki backups/ klasörüne)
    try:
        from backup import start_backup_scheduler
    except ImportError:
        from backend.backup import start_backup_scheduler
    start_backup_scheduler()

# --- Models ---
class ProfileUpdateRequest(BaseModel):
    university_id: str = Field(..., max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    current_level: str = Field(..., pattern=r"^(?i)(A1|A2|B1|B2|C1|C2)$")
    target_score: Optional[int] = Field(65, ge=0, le=100)

    @field_validator("university_id", "current_level", mode="before")
    @classmethod
    def sanitize_strings(cls, v):
        return sanitize_text(v, strip_tags=True)

class ExamSubmitRequest(BaseModel):
    university_id: str = Field(..., max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    level: str = Field(..., max_length=10, pattern=r"^[a-zA-Z0-9]+$")
    duration_seconds: int = Field(..., ge=0, le=86400)
    answers: Dict[str, str] = Field(...) # question_id -> chosen option key (e.g. "B")
    question_times: Optional[Dict[str, int]] = Field(default_factory=dict)
    is_mistake_practice: Optional[bool] = False
    # Sınavda gösterilen TÜM soru kimlikleri. Verilirse boş bırakılanlar yanlış sayılır;
    # eskiden puan "doğru / cevaplanan" idi ve boş bırakmak puanı şişiriyordu.
    question_ids: Optional[List[str]] = Field(default=None, max_length=500)

    @field_validator("answers", mode="before")
    @classmethod
    def sanitize_answers(cls, v):
        if not isinstance(v, dict):
            return v
        cleaned = {}
        for q_id, ans in v.items():
            s_qid = sanitize_text(str(q_id), strip_tags=True, max_length=100)
            s_ans = sanitize_text(str(ans), strip_tags=True, max_length=50)
            cleaned[s_qid] = s_ans
        return cleaned

class VocabStatusRequest(BaseModel):
    status: str = Field(..., pattern=r"^(mastered|learning|unreviewed)$")

class EssayEvaluateRequest(BaseModel):
    essay: str = Field(..., min_length=1, max_length=20000)
    prompt: Optional[str] = Field("General Academic Essay", max_length=1000)
    university_id: Optional[str] = Field("general", max_length=50)
    level: Optional[str] = Field("B2", max_length=10)

    @field_validator("essay", "prompt", "university_id", "level", mode="before")
    @classmethod
    def sanitize_inputs(cls, v):
        return sanitize_text(v, strip_tags=False)

class SpeakingEvaluateRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=10000)
    task_id: Optional[str] = Field("spk_boun_01", max_length=50)
    duration_seconds: Optional[int] = Field(60, ge=1, le=3600)

    @field_validator("transcript", "task_id", mode="before")
    @classmethod
    def sanitize_inputs(cls, v):
        return sanitize_text(v, strip_tags=False)

class SyncPushRequest(BaseModel):
    """Mobilin çevrimdışıyken biriktirdiği değişiklikler (giden kutusu)."""
    profile: Optional[Dict[str, Any]] = None
    mistakes: Optional[List[Dict[str, Any]]] = Field(default=None, max_length=2000)
    resolved_mistakes: Optional[List[str]] = Field(default=None, max_length=2000)
    vocab_progress: Optional[Dict[str, str]] = None
    exam_attempts: Optional[List[Dict[str, Any]]] = Field(default=None, max_length=200)
    # Mobil 2.4.0+: anahtarı cihazda olmayan dinleme denemesi, puanı burada hesaplanır.
    listening_attempts: Optional[List[Dict[str, Any]]] = Field(default=None, max_length=200)

class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=100)
    university_id: Optional[str] = Field("itu", max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    student_number: Optional[str] = Field("", max_length=30, pattern=r"^[a-zA-Z0-9_-]*$")
    # Ayrı beyanlar (KVKK Kurulu 2026/347 ilke kararı: aydınlatma ile onaylar iç içe alınmaz):
    # terms_accepted: Kullanıcı Sözleşmesi kabulü ve yaş beyanı (ZORUNLU)
    # privacy_notice_ack: Aydınlatma Metni'nin okunduğu bilgisi (ZORUNLU; onay değildir).
    #   Gönderilmezse (Android v2.1 ve öncesi tek kutu kullanır) eski birleşik kutu kabul edilir.
    # marketing_consent: 6563 sayılı Kanun kapsamında ticari elektronik ileti onayı (İSTEĞE BAĞLI)
    # explicit_consent: eski istemcilerden gelen açık rıza kutusu; yalnızca kayıt altına alınır.
    terms_accepted: bool = False
    privacy_notice_ack: Optional[bool] = None
    marketing_consent: bool = False
    explicit_consent: bool = False

    @field_validator("full_name", "username", "student_number", mode="before")
    @classmethod
    def sanitize_fields(cls, v):
        return sanitize_text(v, strip_tags=True)

class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("identifier", mode="before")
    @classmethod
    def sanitize_identifier(cls, v):
        return sanitize_text(v, strip_tags=True)

class StudentVerifyRequest(BaseModel):
    user_id: Optional[int] = Field(1, ge=1)
    university_id: str = Field(..., max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    edu_email: str = Field(..., min_length=5, max_length=255, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    student_number: str = Field(..., min_length=4, max_length=30, pattern=r"^[a-zA-Z0-9_-]+$")
    notes: Optional[str] = Field("", max_length=500)

    @field_validator("notes", "student_number", mode="before")
    @classmethod
    def sanitize_inputs(cls, v):
        return sanitize_text(v, strip_tags=True)

class StudentOtpRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    student_number: Optional[str] = Field("", max_length=30, pattern=r"^[a-zA-Z0-9_-]*$")

    @field_validator("email", "student_number", mode="before")
    @classmethod
    def sanitize_inputs(cls, v):
        return sanitize_text(v, strip_tags=True)

class StudentOtpVerifyRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    otp_code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    user_id: Optional[int] = Field(1, ge=1)

    @field_validator("email", "otp_code", mode="before")
    @classmethod
    def sanitize_inputs(cls, v):
        return sanitize_text(v, strip_tags=True)

class DocumentScanRequest(BaseModel):
    user_id: Optional[int] = Field(1, ge=1)
    document_text: Optional[str] = Field(None, max_length=50000)
    sample_key: Optional[str] = Field(None, max_length=50)

class Init3DSRequest(BaseModel):
    user_id: Optional[int] = Field(1, ge=1)
    university_id: str = Field(..., max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    card_holder: Optional[str] = Field("Öğrenci", max_length=100)
    card_number: str = Field(..., min_length=12, max_length=30)
    expire_month: Optional[str] = Field("12", max_length=4)
    expire_year: Optional[str] = Field("28", max_length=4)
    cvv: str = Field(..., min_length=3, max_length=4)
    amount_try: Optional[float] = Field(50.0, ge=1.0)

    @field_validator("card_holder", mode="before")
    @classmethod
    def sanitize_holder(cls, v):
        return sanitize_text(v, strip_tags=True)

    @field_validator("card_number")
    @classmethod
    def validate_card_number(cls, v):
        clean = re.sub(r"[\s-]", "", v or "")
        if not clean.isdigit() or len(clean) < 12 or len(clean) > 19:
            raise ValueError("Geçersiz kredi kartı numarası: 12-19 haneli sayısal değer olmalıdır.")
        return clean

    @field_validator("cvv")
    @classmethod
    def validate_cvv(cls, v):
        clean = (v or "").strip()
        if not clean.isdigit() or len(clean) < 3 or len(clean) > 4:
            raise ValueError("Geçersiz CVV kodu: 3 veya 4 haneli sayısal değer olmalıdır.")
        return clean

class UnlockMembershipRequest(BaseModel):
    user_id: Optional[int] = Field(1, ge=1)
    university_id: str = Field(..., max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    card_holder: Optional[str] = Field("Öğrenci", max_length=100)
    card_number: Optional[str] = Field("**** **** **** 4242", max_length=30)
    session_id: Optional[str] = Field(None, max_length=100)
    sms_code: Optional[str] = Field(None, max_length=20)

    @field_validator("card_holder", "card_number", "session_id", "sms_code", mode="before")
    @classmethod
    def sanitize_membership_inputs(cls, v):
        if v is None:
            return None
        return sanitize_text(v, strip_tags=True)

class GoogleAuthRequest(BaseModel):
    token: Optional[str] = Field(None, max_length=2000)
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    name: Optional[str] = Field(None, max_length=100)
    full_name: Optional[str] = Field(None, max_length=100)
    avatar_url: Optional[str] = Field(None, max_length=1000)

    @field_validator("email", "name", "full_name", mode="before")
    @classmethod
    def sanitize_auth_fields(cls, v):
        if v is None:
            return None
        return sanitize_text(str(v), strip_tags=True)

class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")

    @field_validator("email", mode="before")
    @classmethod
    def sanitize_email(cls, v):
        return sanitize_text(str(v), strip_tags=True)

class ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    reset_code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(..., min_length=6, max_length=128)

    @field_validator("email", "reset_code", mode="before")
    @classmethod
    def sanitize_reset_fields(cls, v):
        return sanitize_text(str(v), strip_tags=True)

@app.get("/api/config")
def public_config():
    """İstemcinin hangi akışları göstereceğini bilmesi için (gizli bilgi içermez)."""
    return {
        "demo_mode": DEMO_MODE,
        "google_client_id": GOOGLE_CLIENT_ID or None,
        "paytr_configured": is_paytr_live_configured(),
        "email_configured": email_configured(),
        # "Şifremi unuttum" yalnızca kod gerçekten e-postayla gidebiliyorsa gösterilir
        "password_reset_available": email_configured() or DEMO_MODE,
        "membership_price_try": MEMBERSHIP_PRICE_TRY,
    }

# --- Hukuki metin sürümleri (metin değişince tarihi güncelleyin; eski onaylar geçmişte kalır) ---
LEGAL_VERSIONS = {
    "kullanici_sozlesmesi": "2026-11-25",
    "aydinlatma_metni": "2026-11-26",
    "ticari_ileti": "2026-11-25",
    "acik_riza": "2025-legacy",
}


def _registration_consents(req: "RegisterRequest") -> List[Dict[str, str]]:
    legacy = req.privacy_notice_ack is None
    channel = "legacy-combined" if legacy else "web"
    entries = [
        {"doc_key": "kullanici_sozlesmesi", "doc_version": LEGAL_VERSIONS["kullanici_sozlesmesi"], "action": "accepted", "channel": channel},
        {"doc_key": "aydinlatma_metni", "doc_version": LEGAL_VERSIONS["aydinlatma_metni"], "action": "acknowledged", "channel": channel},
    ]
    if req.marketing_consent:
        entries.append({"doc_key": "ticari_ileti", "doc_version": LEGAL_VERSIONS["ticari_ileti"], "action": "granted", "channel": channel})
    if req.explicit_consent:
        entries.append({"doc_key": "acik_riza", "doc_version": LEGAL_VERSIONS["acik_riza"], "action": "granted", "channel": channel})
    return entries


class MarketingConsentRequest(BaseModel):
    granted: bool


@app.get("/api/consents")
def get_consents_endpoint(request: Request):
    """Kullanıcının hukuki onay durumu ve geçmişi (Hesabım ekranı)."""
    uid = _current_user_id(request)
    return {"versions": LEGAL_VERSIONS, **get_consent_state(uid)}


@app.post("/api/consents/marketing")
def set_marketing_consent_endpoint(req: MarketingConsentRequest, request: Request):
    """Ticari elektronik ileti onayı verme / geri çekme (ret hakkı her an, ücretsiz)."""
    uid = _current_user_id(request)
    record_consents(uid, [{
        "doc_key": "ticari_ileti", "doc_version": LEGAL_VERSIONS["ticari_ileti"],
        "action": "granted" if req.granted else "withdrawn", "channel": "account",
    }], get_client_ip(request), request.headers.get("user-agent", ""))
    return {"status": "ok", "marketing_consent": req.granted}


# --- Authentication & Student Verification Endpoints ---
@app.post("/api/auth/register")
def register_endpoint(req: RegisterRequest, request: Request, background_tasks: BackgroundTasks, _=Depends(rate_limit_register)):
    if not req.terms_accepted:
        raise HTTPException(status_code=400, detail="Kayıt için Kullanıcı Sözleşmesi'ni kabul etmeniz gerekir.")
    if req.privacy_notice_ack is False:
        raise HTTPException(status_code=400, detail="Kayıt için KVKK Aydınlatma Metni'ni okuduğunuzu işaretlemeniz gerekir.")
    try:
        user = create_user(
            email=req.email,
            username=req.username,
            password=req.password,
            full_name=req.full_name,
            university_id=req.university_id or "itu",
            student_number=req.student_number or "",
            terms_accepted=True,
            explicit_consent=bool(req.explicit_consent),
        )
        record_consents(user["id"], _registration_consents(req), get_client_ip(request),
                        request.headers.get("user-agent", ""))
        token, expires_in = create_session_token(user["id"], user["username"], user["email"])
        # Hoş geldin + e-posta doğrulama tek e-postada (Brevo günlük kotası boşa harcanmasın).
        user["email_verified"] = False
        user["verification_email_sent"] = _send_verification_link(
            request, background_tasks, user["id"], user.get("full_name") or user["username"], welcome=True
        )
        return {
            "status": "success",
            "user": user,
            "token": token,
            "token_type": "Bearer",
            "expires_in": expires_in
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Kayıt oluşturulamadı: {str(e)}")

@app.post("/api/auth/login")
def login_endpoint(req: LoginRequest, request: Request, _=Depends(rate_limit_login)):
    enforce_rate_limit(request, scope="login_account", max_requests=5, window_seconds=60, identifier=req.identifier)
    user = authenticate_user(req.identifier, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Geçersiz kullanıcı adı/e-posta veya şifre.")
    uni = next((u for u in universities_data if u["id"] == user.get("university_id")), universities_data[0])
    user["university"] = uni
    token, expires_in = create_session_token(user["id"], user["username"], user["email"])
    return {
        "status": "success",
        "user": user,
        "token": token,
        "token_type": "Bearer",
        "expires_in": expires_in
    }

@app.post("/api/auth/google")
def google_auth_endpoint(req: GoogleAuthRequest, request: Request):
    enforce_rate_limit(request, scope="auth_google", max_requests=10, window_seconds=60, identifier=req.email)
    display_name = req.full_name or req.name or ""
    email = req.email

    if GOOGLE_CLIENT_ID:
        # Google ID token'ını Google'a doğrulat; e-posta istemciden değil token'dan alınır.
        if not req.token:
            raise HTTPException(status_code=401, detail="Google kimlik belirteci eksik.")
        try:
            r = httpx.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": req.token}, timeout=5)
        except httpx.HTTPError:
            raise HTTPException(status_code=503, detail="Google doğrulama servisine ulaşılamadı.")
        info = r.json() if r.status_code == 200 else {}
        if (
            info.get("aud") != GOOGLE_CLIENT_ID
            or info.get("iss") not in ("accounts.google.com", "https://accounts.google.com")
            or str(info.get("email_verified")).lower() != "true"
            or not info.get("email")
        ):
            raise HTTPException(status_code=401, detail="Google kimliği doğrulanamadı.")
        email = info["email"]
        display_name = info.get("name") or display_name
    else:
        # Gerçek Google girişi yapılandırılmadıysa simülasyon yalnızca geliştirmede açıktır.
        _require_demo("Google ile giriş")

    user = upsert_google_user(email=email, name=display_name, avatar_url=req.avatar_url or "")
    uni = next((u for u in universities_data if u["id"] == user.get("university_id")), universities_data[0])
    user["university"] = uni
    token, expires_in = create_session_token(user["id"], user["username"], user["email"])
    return {
        "status": "success",
        "access_token": token,
        "token": token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "user": user,
        "provider": "google"
    }

@app.post("/api/auth/forgot-password")
def forgot_password_endpoint(req: ForgotPasswordRequest, request: Request, background_tasks: BackgroundTasks):
    """
    Kayıtlı bir hesap varsa 6 haneli kodu o hesabın e-postasına gönderir.
    Yanıt, hesap olsa da olmasa da AYNIDIR (e-posta adresinin kayıtlı olup olmadığı sızmaz)
    ve kod asla yanıtta dönmez (yalnızca DEMO_MODE hariç).
    """
    enforce_rate_limit(request, scope="auth_forgot_password", max_requests=5, window_seconds=60, identifier=req.email)
    if not email_configured() and not DEMO_MODE:
        raise HTTPException(status_code=503, detail="Şifre sıfırlama şu an kullanılamıyor. Lütfen yöneticiyle iletişime geçin.")

    # Her e-posta için 60 sn bekleme — hesap olsun olmasın aynı davranış
    email_key = "forgot_cooldown:" + req.email.lower().strip()
    allowed, _, retry_after = rate_limiter.is_allowed(email_key, 1, 60)
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Lütfen yeni bir kod istemeden önce {retry_after} saniye bekleyin.",
                            headers={"Retry-After": str(retry_after)})

    generic = {
        "status": "success",
        "success": True,
        "message": "Bu e-posta adresiyle kayıtlı bir hesap varsa 6 haneli bir kod gönderildi. "
                   "Gelen kutunuzu ve gereksiz (spam) klasörünü kontrol edin.",
        "cooldown_seconds": 60,
        "expires_in_seconds": 900,
    }
    if not user_exists_with_email(req.email):
        return generic

    res = request_password_reset(email=req.email)
    if not res.get("success"):
        return generic
    if email_configured():
        # Arka planda gönder: yanıt süresi hesabın var olup olmadığını ele vermesin
        background_tasks.add_task(send_password_reset_email, res["email"], res["reset_code"])
    if DEMO_MODE:
        generic.update({k: res[k] for k in ("reset_code", "reset_code_sandbox", "demo_code") if k in res})
    return generic

@app.post("/api/auth/reset-password")
def reset_password_endpoint(req: ResetPasswordRequest, request: Request):
    enforce_rate_limit(request, scope="auth_reset_password", max_requests=10, window_seconds=60, identifier=req.email)
    res = confirm_password_reset(email=req.email, reset_code=req.reset_code, new_password=req.new_password)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("detail", "Şifre sıfırlama başarısız."))
    return res

# ---------------- E-posta doğrulama ve öğrencinin hesabını silmesi ----------------

def _email_link_base(request: Request) -> str:
    """E-postadaki bağlantının kökü. İsteğin Host başlığına GÜVENİLMEZ (başlığı uyduran biri doğrulama
    bağlantısını kendi sitesine yönlendirebilirdi); yalnızca SITE_URL ya da sabit alan adı. Yerel geliştirmede
    istek localhost'tan geliyorsa o kullanılır."""
    env_url = os.getenv("SITE_URL", "").strip().rstrip("/")
    if env_url:
        return env_url
    host = (request.url.hostname or "").lower()
    if host in ("localhost", "127.0.0.1", "testserver"):
        return str(request.base_url).rstrip("/")
    return DEFAULT_PUBLIC_URL.rstrip("/")


def _send_verification_link(request: Request, background_tasks: BackgroundTasks, user_id: int,
                            full_name: str, welcome: bool = False) -> bool:
    if not email_configured():
        return False
    created = create_email_verification(user_id)
    if not created:
        return False
    link = f"{_email_link_base(request)}/api/auth/verify-email?token={created['token']}"
    background_tasks.add_task(send_verification_email, created["email"], full_name, link, EMAIL_VERIFY_HOURS, welcome)
    return True


class AccountDeleteRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)
    confirm: bool = False


@app.get("/api/auth/verify-email")
def verify_email_endpoint(request: Request, token: str = Query("", max_length=200)):
    """E-postadaki bağlantı buraya gelir; sonuç ana sayfada bildirim olarak gösterilir."""
    enforce_rate_limit(request, scope="email_verify_link", max_requests=20, window_seconds=600)
    res = confirm_email_verification(token)
    durum = {"ok": "dogrulandi", "already": "dogrulandi", "expired": "suresi-doldu"}.get(res["status"], "gecersiz")
    return RedirectResponse(f"/?eposta={durum}", status_code=302)


@app.post("/api/auth/verify-email/resend")
def resend_verification_endpoint(request: Request, background_tasks: BackgroundTasks):
    uid = _current_user_id(request)
    enforce_rate_limit(request, scope="email_verify_resend", max_requests=3, window_seconds=3600, identifier=str(uid))
    profile = get_profile(uid)
    if profile.get("email_verified"):
        return {"sent": False, "already_verified": True}
    if not email_configured():
        raise HTTPException(status_code=503, detail="E-posta gönderimi şu an kullanılamıyor. Lütfen daha sonra tekrar deneyin.")
    sent = _send_verification_link(request, background_tasks, uid, profile.get("full_name") or profile.get("username") or "")
    return {"sent": sent, "already_verified": False, "email": profile.get("email")}


@app.post("/api/account/delete")
def delete_own_account_endpoint(req: AccountDeleteRequest, request: Request, background_tasks: BackgroundTasks):
    """Öğrenci, şifresini girerek hesabını ve tüm çalışma verilerini siler (KVKK md. 11, Google Play şartı)."""
    uid = _current_user_id(request)
    enforce_rate_limit(request, scope="account_delete", max_requests=5, window_seconds=600, identifier=str(uid))
    if not req.confirm:
        raise HTTPException(status_code=400, detail="Silme işlemini onaylamanız gerekir.")
    res = delete_own_account(uid, req.password)
    if not res.get("success"):
        raise HTTPException(status_code=res.get("code", 400), detail=res.get("detail"))
    try:
        log_admin_action("self_delete", str(uid), "Öğrenci hesabını kendisi sildi", admin="ogrenci", ip=get_client_ip(request))
    except Exception:
        pass
    if email_configured() and res.get("email"):
        background_tasks.add_task(send_account_deleted_email, res["email"], res.get("full_name") or "")
    return {"deleted": True}


@app.get("/api/auth/me")
def current_user_endpoint(request: Request):
    token_user = require_current_user(request)
    target_id = token_user["user_id"]
    user = get_profile(target_id)
    uni = next((u for u in universities_data if u["id"] == user.get("university_id")), universities_data[0])
    user["university"] = uni
    user["authenticated_via"] = "bearer_token"
    return user

@app.post("/api/student/verify")
def student_verify_endpoint(req: StudentVerifyRequest, request: Request):
    token_user = require_current_user(request)
    res = verify_student(
        user_id=token_user["user_id"],
        university_id=req.university_id,
        edu_email=req.edu_email,
        student_number=req.student_number,
        doc_note=req.notes or ""
    )
    return res

@app.post("/api/student/request-otp")
def student_request_otp_endpoint(req: StudentOtpRequest, request: Request, background_tasks: BackgroundTasks,
                                 _=Depends(rate_limit_otp_request)):
    require_current_user(request)
    if not req.email or "@" not in req.email:
        raise HTTPException(status_code=400, detail="Geçerli bir e-posta adresi giriniz.")
    enforce_rate_limit(request, scope="otp_request_email", max_requests=3, window_seconds=60, identifier=req.email)
    if not email_configured() and not DEMO_MODE:
        raise HTTPException(status_code=503, detail="E-posta doğrulaması şu an kullanılamıyor.")
    # Kod yalnızca üniversite adreslerine gönderilir (rastgele adreslere e-posta atılamasın)
    if not DEMO_MODE and not req.email.lower().strip().endswith(".edu.tr"):
        raise HTTPException(status_code=400, detail="Lütfen .edu.tr uzantılı üniversite e-postanızı girin.")
    res = create_student_otp(email=req.email, student_number=req.student_number or "")
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("detail", "OTP kodu oluşturulamadı."))
    if email_configured() and res.get("otp_code"):
        background_tasks.add_task(send_student_otp_email, res["email"], res["otp_code"])
    return _hide_codes(res)

@app.post("/api/student/verify-otp")
def student_verify_otp_endpoint(req: StudentOtpVerifyRequest, request: Request, _=Depends(rate_limit_otp_verify)):
    if not req.email or not req.otp_code:
        raise HTTPException(status_code=400, detail="E-posta ve 6 haneli doğrulama kodunu eksiksiz giriniz.")
    enforce_rate_limit(request, scope="otp_verify_email", max_requests=5, window_seconds=60, identifier=req.email)
    token_user = require_current_user(request)
    res = verify_student_otp(email=req.email, otp_code=req.otp_code, user_id=token_user["user_id"])
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("detail", "Doğrulama başarısız."))
    return res


@app.get("/api/student/status")
def student_status_endpoint(request: Request):
    return get_verification_status(require_current_user(request)["user_id"])

@app.get("/api/student/sample-documents")
def get_sample_documents():
    return {
        k: {
            "key": k,
            "title": f"{k.upper()} E-Devlet Öğrenci Belgesi Örneği",
            "content": v.strip()
        } for k, v in SAMPLE_DOCUMENTS.items()
    }

async def _process_scanned_document(doc_text: str, filename: str, target_user_id: int):
    if not doc_text or len(doc_text.strip()) < 10:
        raise HTTPException(
            status_code=400, 
            detail="Öğrenci belgesi metni okunamadı. Lütfen geçerli bir PDF yükleyin veya E-Devlet barkodlu metni yapıştırın."
        )

    scan_res = scan_student_document(doc_text, filename)
    if not scan_res.get("success"):
        raise HTTPException(
            status_code=400,
            detail=scan_res.get("error", "Öğrenci belgesinde tanınan bir üniversite tespit edilemedi.")
        )

    matched_uni = scan_res["matched_university_id"]
    db_res = verify_student_by_document(
        user_id=target_user_id,
        matched_uni_id=matched_uni,
        student_number=scan_res.get("student_number", ""),
        barcode=scan_res.get("document_barcode", ""),
        doc_snippet=scan_res.get("matched_snippet", "")
    )

    uni_obj = next((u for u in universities_data if u["id"] == matched_uni), None)

    return {
        "success": True,
        "matched_university_id": matched_uni,
        "matched_university_name": scan_res.get("matched_university_name", matched_uni),
        "university": uni_obj,
        "student_name": scan_res.get("student_name", ""),
        "faculty": scan_res.get("faculty", ""),
        "department": scan_res.get("department", ""),
        "student_number": scan_res.get("student_number", ""),
        "document_barcode": scan_res.get("document_barcode", ""),
        "is_active_student": scan_res.get("is_active_student", True),
        "confidence": scan_res.get("confidence", "high"),
        "verification_checks": scan_res.get("verification_checks", {}),
        "unlocked_universities": db_res.get("unlocked_universities", [matched_uni, "general"]),
        "message": scan_res.get("message", "Belgeniz başarıyla tarandı ve onaylandı.")
    }

@app.post("/api/student/scan-document")
async def scan_student_document_endpoint(req: DocumentScanRequest, request: Request):
    target_user_id = require_current_user(request)["user_id"]

    doc_text = ""
    filename = ""

    if req.sample_key:
        # Örnek belgeler herkese açık; bunlarla doğrulama yalnızca demoda yapılabilir.
        _require_demo("Örnek belge ile doğrulama")
    if req.sample_key and req.sample_key in SAMPLE_DOCUMENTS:
        doc_text = SAMPLE_DOCUMENTS[req.sample_key]
        filename = f"{req.sample_key}_edevlet.txt"
    elif req.document_text:
        doc_text = req.document_text
        filename = "uploaded_text.txt"

    return await _process_scanned_document(doc_text, filename, target_user_id)

@app.post("/api/student/upload-document")
async def upload_student_document_endpoint(
    request: Request,
    file: UploadFile = File(...),
):
    target_user_id = require_current_user(request)["user_id"]

    filename = file.filename or "belge.pdf"
    content = await file.read()
    doc_text = extract_text_from_bytes(content, filename)
    return await _process_scanned_document(doc_text, filename, target_user_id)

@app.post("/api/membership/3d-init")
def init_3ds_payment_endpoint(req: Init3DSRequest, request: Request):
    # Simüle 3D Secure: SMS'i banka değil sunucu üretiyor; gerçek ödeme PayTR iFrame ile alınır.
    _require_demo("Simüle 3D Secure ödeme")
    target_id = require_current_user(request)["user_id"]

    session_data = create_3ds_session(
        user_id=target_id,
        university_id=req.university_id,
        card_holder=req.card_holder or "Öğrenci",
        card_number=req.card_number,
        amount_try=MEMBERSHIP_PRICE_TRY
    )
    return _hide_codes(session_data)

@app.post("/api/membership/unlock")
def unlock_membership_endpoint(req: UnlockMembershipRequest, request: Request):
    # Canlıda üyelik YALNIZCA PayTR'nin imzalı bildirimiyle (/api/payment/paytr/callback) açılır.
    _require_demo("Simüle ödeme ile üyelik açma")
    target_id = require_current_user(request)["user_id"]

    # Ödeme oturumu olmadan kilit açılamaz (eskiden session_id gönderilmezse 3DS atlanıyordu).
    if not req.session_id or not req.sms_code:
        raise HTTPException(status_code=400, detail="3D Secure oturum kimliği ve SMS doğrulama kodu zorunludur.")
    verify_res = verify_3ds_code(req.session_id, req.sms_code)
    if not verify_res.get("success"):
        raise HTTPException(status_code=400, detail=verify_res.get("detail", "3D Secure SMS doğrulaması başarısız."))
    session_info = verify_res.get("session", {})
    # Oturum, bu kullanıcıya ve bu üniversiteye ait olmalı.
    if session_info.get("user_id") != target_id or session_info.get("university_id") != req.university_id:
        raise HTTPException(status_code=403, detail="Bu ödeme oturumu size veya bu üniversiteye ait değil.")
    card_holder = session_info.get("card_holder") or "Öğrenci"
    card_last_four = (session_info.get("card_number_masked") or "0000")[-4:]

    res = unlock_university_membership(
        user_id=target_id,
        university_id=req.university_id,
        card_holder=card_holder,
        card_last_four=card_last_four,
        price_try=MEMBERSHIP_PRICE_TRY,
        session_id=req.session_id
    )
    return res

@app.get("/api/membership/check")
def check_membership_endpoint(university_id: str, request: Request):
    has_access = _has_access(get_current_user_from_request(request), university_id)
    return {
        "university_id": university_id,
        "has_access": has_access,
        "price_try": 50.0,
        "requires_membership": not has_access
    }


class PayTRTokenRequest(BaseModel):
    university_id: str = Field(..., max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    # PayTR müşteri telefonu zorunlu tutuyor (dolandırıcılık kontrolü)
    user_phone: str = Field(..., min_length=10, max_length=20)
    # Ön Bilgilendirme + Mesafeli Satış Sözleşmesi + cayma hakkı istisnası onayı (Yönetmelik md. 7, 15/ğ)
    pre_info_accepted: bool = False

    @field_validator("user_phone")
    @classmethod
    def normalize_phone(cls, v):
        digits = re.sub(r"\D", "", v or "")
        if digits.startswith("90") and len(digits) == 12:
            digits = "0" + digits[2:]
        if len(digits) == 10 and digits.startswith("5"):
            digits = "0" + digits
        if not re.fullmatch(r"05\d{9}", digits):
            raise ValueError("Geçerli bir cep telefonu girin (05XX XXX XX XX).")
        return digits


def _payer_ip(request: Request) -> str:
    """PayTR gerçek müşteri IP'sini ister; güvenilir aracı kuralları get_client_ip'te."""
    return get_client_ip(request)


def _paytr_result_url(request: Request, outcome: str) -> str:
    base = str(request.base_url).rstrip("/")
    proto = (request.headers.get("X-Forwarded-Proto") or "").strip()
    if proto in ("http", "https") and base.startswith(("http://", "https://")):
        base = proto + "://" + base.split("://", 1)[1]
    return f"{base}/odeme-sonuc?durum={outcome}"


@app.post("/api/payment/paytr/token")
def create_paytr_token_endpoint(req: PayTRTokenRequest, request: Request):
    """
    PayTR iFrame ödemesini başlatır: bir 'pending' sipariş açar ve PayTR'den ödeme sayfası
    token'ı alır. Kart bilgisi hiçbir zaman bu sunucuya gelmez; PayTR'nin penceresinde girilir.
    Kilit burada AÇILMAZ — yalnızca PayTR'nin imzalı bildirimi (/callback) açar.
    """
    target_id = _current_user_id(request)
    if not req.pre_info_accepted:
        raise HTTPException(status_code=400, detail="Ödemeden önce Ön Bilgilendirme Formu ve Mesafeli Satış Sözleşmesi'ni onaylamanız gerekir.")
    if not is_paytr_live_configured():
        raise HTTPException(status_code=503, detail="Ödeme altyapısı henüz yapılandırılmadı.")
    if not any(u["id"] == req.university_id for u in universities_data) or req.university_id == "general":
        raise HTTPException(status_code=400, detail="Bilinmeyen üniversite.")
    if check_university_access(target_id, req.university_id):
        raise HTTPException(status_code=400, detail="Bu üniversitenin içeriği hesabınızda zaten açık.")

    profile = get_profile(target_id)
    email = (profile.get("email") or "").strip()
    if not email or not email.isascii():
        raise HTTPException(status_code=400, detail="Ödeme için hesabınızdaki e-posta adresi Türkçe karakter içermemeli.")

    res = generate_paytr_iframe_token(
        user_id=target_id,
        university_id=req.university_id,
        email=email,
        user_name=(profile.get("full_name") or profile.get("username") or "PrepKampus Ogrencisi")[:60],
        user_ip=_payer_ip(request),
        price_try=MEMBERSHIP_PRICE_TRY,
        user_phone=req.user_phone,
        ok_url=_paytr_result_url(request, "basarili"),
        fail_url=_paytr_result_url(request, "basarisiz"),
    )
    if res.get("status") != "success":
        raise HTTPException(status_code=400, detail=res.get("reason", "PayTR ödeme sayfası açılamadı."))
    create_paytr_order(res["merchant_oid"], target_id, req.university_id, int(round(MEMBERSHIP_PRICE_TRY * 100)))
    return {
        "merchant_oid": res["merchant_oid"],
        "iframe_url": res["iframe_url"],
        "amount_try": MEMBERSHIP_PRICE_TRY,
    }


@app.get("/api/payment/paytr/orders/{merchant_oid}")
def paytr_order_status_endpoint(merchant_oid: str, request: Request):
    """Web, ödeme penceresi açıkken bunu sorar; kilit açıldı mı burada görünür."""
    uid = _current_user_id(request)
    order = get_paytr_order(merchant_oid[:64])
    if not order or order["user_id"] != uid:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")
    profile = get_profile(uid)
    return {
        "merchant_oid": order["merchant_oid"],
        "university_id": order["university_id"],
        "status": order["status"],
        "unlocked_universities": profile.get("unlocked_universities", []),
    }


@app.post("/api/payment/paytr/callback")
async def paytr_webhook_callback_endpoint(request: Request):
    """
    PayTR Resmi Bildirim URL (Webhook Adım 2):
    PayTR sunucusundan gelen POST isteğini HMAC-SHA256 ile doğrular,
    ödemesi onaylanan üniversitenin kilidini açar ve 'OK' yanıtı döner.
    """
    form = await request.form()
    merchant_oid = str(form.get("merchant_oid", ""))
    status_val = str(form.get("status", ""))
    total_amount = str(form.get("total_amount", ""))
    received_hash = str(form.get("hash", ""))

    if not verify_paytr_callback_hash(merchant_oid, status_val, total_amount, received_hash):
        raise HTTPException(status_code=400, detail="PAYTR notification failed: bad hash")

    # Bildirim imzalı; artık PayTR'ye her durumda "OK" dönülür (aksi halde tekrar tekrar gönderir).
    order = get_paytr_order(merchant_oid)
    if not order:
        return PlainTextResponse("OK")  # bizim açmadığımız sipariş: hiçbir hesaba dokunma

    paid_kurus = int(total_amount) if total_amount.isdigit() else 0
    if status_val == "success":
        if paid_kurus < order["amount_kurus"]:
            finish_paytr_order(merchant_oid, "amount_mismatch", paid_kurus, "Ödenen tutar sipariş tutarından düşük")
        elif finish_paytr_order(merchant_oid, "success", paid_kurus):
            # Yalnızca 'pending' -> 'success' geçişini yapan bildirim kilidi açar (tekrarlar açmaz)
            unlock_university_membership(
                user_id=order["user_id"],
                university_id=order["university_id"],
                card_holder="PayTR Sanal POS",
                card_last_four="PAYT",
                price_try=paid_kurus / 100.0,
                session_id=merchant_oid,
            )
    else:
        reason = f'{form.get("failed_reason_code", "")} {form.get("failed_reason_msg", "")}'.strip()
        finish_paytr_order(merchant_oid, "failed", paid_kurus, reason)

    return PlainTextResponse("OK")



# --- API Routes ---
@app.get("/api/universities")
def get_universities():
    return universities_data

@app.get("/api/universities/{uni_id}")
def get_university_by_id(uni_id: str):
    for u in universities_data:
        if u["id"] == uni_id:
            return u
    raise HTTPException(status_code=404, detail="University not found")


@app.get("/api/public/counts")
def get_public_counts():
    """Tanıtım sayfası rakamları için gerçek zamanlı (girişsiz) içerik sayıları."""
    return {
        "universities": len([u for u in universities_data if u.get("id") != "general"]),
        "questions": len(questions_data),
        "vocabulary": len(vocabulary_data),
        "lessons": len(lesson_path.topics),
        "listening": len(listening_data),
        "speaking": len(speaking_data),
    }

@app.get("/api/profile")
def get_user_profile(request: Request):
    profile = get_profile(_current_user_id(request))
    # attach university details
    uni = next((u for u in universities_data if u["id"] == profile.get("university_id")), universities_data[0])
    profile["university"] = uni
    return profile

@app.post("/api/profile")
def update_user_profile(req: ProfileUpdateRequest, request: Request):
    uid = _current_user_id(request)
    valid_levels = ["A1", "A2", "B1", "B2", "C1", "C2"]
    if req.current_level.upper() not in valid_levels:
        raise HTTPException(status_code=400, detail="Invalid level. Must be one of: A1, A2, B1, B2, C1, C2")
    if not any(u["id"] == req.university_id for u in universities_data):
        raise HTTPException(status_code=400, detail="Bilinmeyen üniversite.")
    return update_profile(uid, req.university_id, req.current_level.upper(), req.target_score or 65)

@app.get("/api/questions")
def get_questions(
    request: Request,
    university_id: Optional[str] = None,
    level: Optional[str] = None,
    category: Optional[str] = None,
    strict_uni: bool = False,
):
    token_user = get_current_user_from_request(request)
    if university_id and university_id not in ["all", "general"]:
        if not _has_access(token_user, university_id):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "membership_required",
                    "message": f"{university_id.upper()} hazırlık sorularını çözmek için 50 TL üyelik gereklidir.",
                    "university_id": university_id,
                    "price_try": 50.0
                }
            )

    filtered = questions_data
    if university_id and university_id != "all":
        if strict_uni or university_id == "general":
            filtered = [q for q in filtered if q["university_id"] == university_id]
        else:
            # Üniversiteye özel sorular en başta, ardından genel havuz
            uni_only = [q for q in filtered if q["university_id"] == university_id]
            gen_only = [q for q in filtered if q["university_id"] == "general"]
            filtered = uni_only + gen_only
    else:
        # "all" eskiden kilitli üniversitelerin sorularını da döndürüyordu.
        filtered = [q for q in filtered if _has_access(token_user, q["university_id"])]
    if level and level != "all":
        filtered = [q for q in filtered if q["level"].upper() == level.upper()]
    if category and category != "all":
        filtered = [q for q in filtered if q.get("category", "").lower() == category.lower()]
    # Sürüm kapısı: tarayıcı ve yeni mobil sürümler puanı sunucudan aldığı için cevap
    # anahtarını almazlar. Başlıksız gelen mobil 2.3.1 eski yanıtı alır (kendi puanlıyor).
    if _anahtar_ayiklanmali(request):
        return [_public_question(q) for q in filtered]
    return filtered

PLACEMENT_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
PLACEMENT_PER_LEVEL = 4


@app.get("/api/placement/questions")
def get_placement_questions(request: Request):
    """Seviye tespit sınavı: her kurdan rastgele 4 özgün (q-orj), okuma parçası gerektirmeyen soru.
    Genel havuzdandır; giriş ve üyelik gerektirmez. Akış istemcide yürür ama DOĞRU/YANLIŞ
    kararı ve sonuçtaki kur SUNUCUDA belirlenir (bkz. /api/placement/answer ve /submit)."""
    result = {}
    for lvl in PLACEMENT_LEVELS:
        pool = [
            q for q in questions_data
            if q["id"].startswith("q-orj-") and q.get("level", "").upper() == lvl
            and not q.get("passage") and len(q.get("options", [])) == 4
        ]
        secilen = random.sample(pool, min(PLACEMENT_PER_LEVEL, len(pool)))
        # Sürüm kapısı: tarayıcı kararı sunucudan alıyor, anahtara ihtiyacı yok.
        result[lvl] = [_public_question(q) for q in secilen] if _anahtar_ayiklanmali(request) else secilen
    return {"levels": PLACEMENT_LEVELS, "per_level": PLACEMENT_PER_LEVEL, "pass_mark": 3, "questions": result}


class PlacementAnswerRequest(BaseModel):
    question_id: str = Field(..., max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    chosen_answer: str = Field(..., max_length=5, pattern=r"^[A-Ea-e]$")


@app.post("/api/placement/answer")
def placement_answer_endpoint(req: PlacementAnswerRequest, _=Depends(rate_limit_general)):
    """Seviye tespitinde TEK bir cevabın doğruluğunu söyler.

    Uyarlamalı akış (bir sonraki sorunun hangi kurdan geleceği) istemcide yürüdüğü için
    istemcinin doğru/yanlış bilgisine ihtiyacı var; ama bu bilgiyi artık cevap
    anahtarından değil sunucudan alıyor. Uç ANONİM: seviye tespiti girişten önce çözülüyor.
    Hiçbir şey kaydedilmez, yalnızca karşılaştırma yapılır.
    """
    q = next((x for x in questions_data if x["id"] == req.question_id), None)
    if not q:
        raise HTTPException(status_code=404, detail="Soru bulunamadı.")
    return {"question_id": q["id"], "is_correct": check_answer(q, req.chosen_answer)}


class PlacementSubmitRequest(BaseModel):
    """Seviye tespitinin tamamı. Kur SUNUCUDA hesaplanır."""
    answers: Dict[str, str] = Field(default_factory=dict)

    @field_validator("answers", mode="before")
    @classmethod
    def sanitize_placement_answers(cls, v):
        if not isinstance(v, dict):
            raise ValueError("answers bir sözlük olmalı")
        if len(v) > 60:
            raise ValueError("Çok fazla cevap gönderildi")
        temiz = {}
        for q_id, ans in v.items():
            if not isinstance(ans, str):
                raise ValueError("Cevaplar metin olmalı")
            temiz[sanitize_text(str(q_id), strip_tags=True, max_length=100)] = \
                sanitize_text(ans, strip_tags=True, max_length=5)
        return temiz


@app.post("/api/placement/submit")
def submit_placement_exam(req: PlacementSubmitRequest, request: Request,
                          _=Depends(rate_limit_general)):
    """Seviye tespitini SUNUCUDA puanlar ve önerilen kuru belirler.

    Eskiden kuru tarayıcı hesaplıyor ve /api/placement/result'a istediği değeri
    yazdırabiliyordu. Artık kur buradan çıkar; oturum varsa hesaba da yazılır.

    Sıralamadan bağımsız hesaplanır: bir kurun geçilmesi yalnızca O KURDAKİ doğru
    sayısına bağlı (PASS_MARK), soruların hangi sırayla sorulduğuna değil.
    """
    q_map = {q["id"]: q for q in questions_data}
    per_level = {lvl: {"level": lvl, "answered": 0, "correct": 0, "passed": None}
                 for lvl in PLACEMENT_LEVELS}

    taninan = 0
    for q_id, chosen in req.answers.items():
        q = q_map.get(q_id)
        if not q:
            continue
        lvl = (q.get("level") or "").upper()
        if lvl not in per_level:
            continue
        taninan += 1
        per_level[lvl]["answered"] += 1
        if check_answer(q, chosen):
            per_level[lvl]["correct"] += 1

    if not taninan:
        raise HTTPException(status_code=400, detail="Tanınan bir cevap gönderilmedi.")

    gecme = min(3, PLACEMENT_PER_LEVEL)
    mastered = None
    for lvl in PLACEMENT_LEVELS:
        d = per_level[lvl]
        if d["answered"] == 0:
            continue
        d["passed"] = d["correct"] >= gecme
        if d["passed"]:
            mastered = lvl

    if mastered:
        i = PLACEMENT_LEVELS.index(mastered)
        level = PLACEMENT_LEVELS[min(i + 1, len(PLACEMENT_LEVELS) - 1)]
    else:
        level = PLACEMENT_LEVELS[0]

    kaydedildi = False
    kullanici = get_current_user_from_request(request)
    if kullanici:
        try:
            # user_id token yükünden geliyor ve metin olabilir; tamsayıya çevir.
            save_placement_result(int(kullanici["user_id"]), level, mastered)
            kaydedildi = True
        except Exception as e:  # noqa: BLE001 - sonucu yine de döndürmek istiyoruz
            print(f"Seviye tespiti kaydedilemedi: {e}")

    return {
        "level": level,
        "mastered": mastered,
        "pass_mark": gecme,
        "per_level": [per_level[l] for l in PLACEMENT_LEVELS],
        "saved": kaydedildi,
    }


@app.get("/api/vocabulary")
def get_vocabulary(
    request: Request,
    level: Optional[str] = None,
    search: Optional[str] = None
):
    token_user = get_current_user_from_request(request)
    progress = get_vocab_progress(token_user["user_id"]) if token_user else {}
    result = []
    clean_search = sanitize_text(search, strip_tags=True, max_length=100) if search else None
    for item in vocabulary_data:
        entry = dict(item)
        entry["status"] = progress.get(item["id"], "unreviewed")
        if level and level != "all" and item["level"].upper() != level.upper():
            continue
        if clean_search:
            query = clean_search.lower()
            if (query not in item["word"].lower() and 
                query not in item["meaning_tr"].lower() and 
                query not in item["definition_en"].lower()):
                continue
        result.append(entry)
    return result

@app.post("/api/vocabulary/{word_id}/status")
def update_word_status(word_id: str, req: VocabStatusRequest, request: Request):
    uid = _current_user_id(request)
    _record_study(request)
    if req.status not in ["mastered", "learning", "unreviewed"]:
        raise HTTPException(status_code=400, detail="Invalid status")
    set_vocab_status(uid, word_id[:100], req.status)
    return {"status": "ok", "word_id": word_id, "new_status": req.status}

@app.get("/api/writing-guides")
def get_writing_guides(level: Optional[str] = None):
    if level and level != "all":
        lvl_upper = level.upper()
        matched = [g for g in writing_guides_data if g.get("level", "").upper() == lvl_upper]
        if matched:
            return matched
        if lvl_upper == "A1":
            return [g for g in writing_guides_data if g.get("level", "").upper() == "A2"]
    return writing_guides_data

@app.get("/api/listening")
def get_listening_list(
    request: Request,
    university_id: Optional[str] = None,
    level: Optional[str] = None,
    type: Optional[str] = None,
    strict_uni: bool = False,
):
    results = listening_data
    if university_id and university_id != "all":
        if strict_uni or university_id == "general":
            results = [item for item in results if item.get("university_id") == university_id]
        else:
            uni_only = [item for item in results if item.get("university_id") == university_id]
            gen_only = [item for item in results if item.get("university_id") == "general"]
            results = uni_only + gen_only
    if type and type != "all":
        results = [item for item in results if item.get("type") == type]
    if level and level != "all":
        lvl_upper = level.upper()
        lvl_matches = [item for item in results if item.get("level", "").upper() == lvl_upper]
        if lvl_matches:
            results = lvl_matches
        elif lvl_upper == "A1":
            a2_matches = [item for item in results if item.get("level", "").upper() == "A2"]
            if a2_matches:
                results = a2_matches
    # Kilitli üniversitelerin dinleme sınavları yalnız erişimi olanlara (eskiden herkese açıktı)
    erisilebilir = _filter_accessible(get_current_user_from_request(request), results)
    # Sürüm kapısı: tarayıcı puanı /api/listening/submit'ten alıyor, anahtara ihtiyacı yok.
    # audio_script KALIR: o bir cevap anahtarı değil, sesin kaynağı.
    if _anahtar_ayiklanmali(request):
        return [_public_listening_track(t) for t in erisilebilir]
    return erisilebilir

@app.get("/api/listening/{item_id}")
def get_listening_detail(item_id: str, request: Request):
    for item in listening_data:
        if item["id"] == item_id:
            _require_item_access(request, item)
            # audio_script burada kalır (sesin kaynağı), yalnızca soruların anahtarı düşer.
            return _public_listening_track(item)
    raise HTTPException(status_code=404, detail="Listening item not found")

class ListeningAnswerRequest(BaseModel):
    question_id: str = Field(..., max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    chosen_answer: str = Field(..., max_length=5, pattern=r"^[A-Ea-e]$")


class ListeningNotesRequest(BaseModel):
    """Not tutarak dinlemede alınan notlar."""
    track_id: str = Field(..., max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    notes: str = Field("", max_length=8000)

    @field_validator("notes", mode="before")
    @classmethod
    def sanitize_notes(cls, v):
        return sanitize_text(v or "", strip_tags=True, max_length=8000)


@app.post("/api/listening/notes")
def save_listening_notes_endpoint(req: ListeningNotesRequest, request: Request):
    """Notları kaydeder. Gerçek sınavda not kağıdı öğrencide kalır; burada da
    parçadan çıkıp geri dönünce notlar kaybolmasın diye saklanır."""
    uid = _current_user_id(request)
    save_listening_notes(uid, req.track_id, req.notes)
    return {"status": "ok", "track_id": req.track_id, "length": len(req.notes)}


@app.get("/api/listening/notes/{track_id}")
def get_listening_notes_endpoint(track_id: str, request: Request):
    uid = _current_user_id(request)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", track_id or ""):
        raise HTTPException(status_code=400, detail="Geçersiz parça kimliği.")
    return {"track_id": track_id, "notes": get_listening_notes(uid, track_id)}


# --- BUEPT okuma görevleri (kısa cevap ve eşleştirme) ---
# Kendi uçları var: mevcut çoktan seçmeli uçların doğrulaması ZAYIFLAMASIN diye
# oradaki ^[A-Ea-e]$ desenlerine dokunulmuyor. Mobil 2.3.1 bu uçları hiç çağırmıyor
# ve bu görevler questions_data'ya katılmadığı için ona hiç ulaşmıyorlar.
class ReadingTaskAnswerRequest(BaseModel):
    question_id: str = Field(..., max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    chosen_answer: str = Field(..., min_length=1, max_length=200)

    @field_validator("chosen_answer", mode="before")
    @classmethod
    def sanitize_chosen(cls, v):
        return sanitize_text(v or "", strip_tags=True, max_length=200)


@app.get("/api/reading-tasks")
def get_reading_tasks(request: Request, university_id: Optional[str] = None,
                      level: Optional[str] = None, task_type: Optional[str] = None):
    results = list(reading_tasks_data)
    if university_id:
        results = [t for t in results if t.get("university_id") == university_id]
    if level:
        results = [t for t in results if (t.get("level") or "").upper() == level.upper()]
    if task_type:
        results = [t for t in results if t.get("task_type") == task_type]
    erisilebilir = _filter_accessible(get_current_user_from_request(request), results)
    return [_public_reading_task(t) for t in erisilebilir]


@app.get("/api/reading-tasks/{task_id}")
def get_reading_task_detail(task_id: str, request: Request):
    for task in reading_tasks_data:
        if task.get("id") == task_id:
            _require_item_access(request, task)
            return _public_reading_task(task)
    raise HTTPException(status_code=404, detail="Okuma görevi bulunamadı.")


@app.post("/api/reading-task/answer")
def reading_task_answer_endpoint(req: ReadingTaskAnswerRequest, request: Request):
    """Okuma görevinde tek bir alt sorunun cevabını işler.

    Eşleştirmede her çift ayrı bir alt sorudur, bu yüzden kısmi puan kendiliğinden doğar.
    """
    uid = _current_user_id(request)
    q = _reading_task_question_map().get(req.question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Okuma görevi sorusu bulunamadı.")

    chosen = req.chosen_answer.strip()
    # Kelime sınırı DOĞRULAMANIN parçası: sessizce kırpmak yerine reddet, yoksa
    # bütün adayları içeren uzun bir cevap puanlamayı kandırabilir.
    azami = q.get("max_words")
    if azami and len(chosen.split()) > int(azami):
        raise HTTPException(status_code=422,
                            detail=f"Cevap en fazla {azami} kelime olmalı.")

    _record_study(request)
    is_correct = check_answer(q, chosen)
    record_question_answers(uid, [{"question_id": q["id"], "university_id": q.get("university_id"),
                                   "level": q.get("level"), "category": q.get("category"),
                                   "is_correct": is_correct}])
    if is_correct:
        resolve_mistake(uid, q["id"])
    else:
        record_mistake(
            user_id=uid,
            question_id=q["id"],
            university_id=q.get("university_id", "general"),
            level=q.get("level", "B2"),
            category=q.get("category", "Reading Task"),
            wrong_answer=chosen[:200],
        )
    return {
        "question_id": q["id"],
        "is_correct": is_correct,
        "correct_answer": q.get("correct_answer"),
        "explanation_tr": q.get("explanation_tr", ""),
    }


class ListeningSubmitRequest(BaseModel):
    """Dinleme sınavının tamamı. Puan SUNUCUDA hesaplanır."""
    track_id: str = Field(..., max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    answers: Dict[str, str] = Field(default_factory=dict)
    duration_seconds: Optional[int] = Field(0, ge=0, le=86400)

    @field_validator("answers", mode="before")
    @classmethod
    def sanitize_listening_answers(cls, v):
        if not isinstance(v, dict):
            raise ValueError("answers bir sözlük olmalı")
        if len(v) > 100:
            raise ValueError("Çok fazla cevap gönderildi")
        temiz = {}
        for q_id, ans in v.items():
            if not isinstance(ans, str):
                raise ValueError("Cevaplar metin olmalı")
            temiz[sanitize_text(str(q_id), strip_tags=True, max_length=100)] = \
                sanitize_text(ans, strip_tags=True, max_length=10)
        return temiz


@app.post("/api/listening/submit")
def submit_listening_exam(req: ListeningSubmitRequest, request: Request):
    """Dinleme sınavını SUNUCUDA puanlar, sonucu kaydeder ve çözümleri döndürür.

    Eskiden puan tarayıcıda hesaplanıyordu ve HİÇBİR YERE kaydedilmiyordu; üstelik
    sunucuya yalnızca YANLIŞ cevaplar bildiriliyordu, yani doğru sayısı ve boş
    bırakılanlar hakkında sunucunun hiç bilgisi yoktu.
    """
    uid = _current_user_id(request)
    track = next((t for t in listening_data if t.get("id") == req.track_id), None)
    if not track:
        raise HTTPException(status_code=404, detail="Dinleme parçası bulunamadı.")
    _require_item_access(request, track)
    _record_study(request)

    sorular = track.get("questions", [])
    if not sorular:
        raise HTTPException(status_code=400, detail="Bu parçada soru yok.")

    return _puanla_dinleme(uid, track, req.answers, req.duration_seconds or 0)


def _puanla_dinleme(uid: int, track: Dict[str, Any], answers: Dict[str, str], duration_seconds: int,
                    created_at: Optional[str] = None) -> Dict[str, Any]:
    """Bir dinleme denemesini sunucudaki anahtarla puanlar ve kaydeder.

    Hem `/api/listening/submit` hem de mobilin çevrimdışı kuyruğa aldığı dinleme
    denemeleri (`/api/sync/push`, `listening_attempts`) bunu kullanır.
    """
    sorular = track.get("questions", [])
    per_question = []
    progress_rows = []
    correct_count = 0
    for q in sorular:
        chosen = (answers.get(q["id"]) or "").strip()
        is_correct = bool(chosen) and check_answer(q, chosen)
        if is_correct:
            correct_count += 1
            resolve_mistake(uid, q["id"])
        elif chosen:
            # Boş bırakılan soru Hata Kasası'na yazılmaz: bilgi eksikliği değil, zaman sorunu olabilir.
            record_mistake(
                user_id=uid,
                question_id=q["id"],
                university_id=track.get("university_id", "general"),
                level=track.get("level", "B2"),
                category="Listening",
                wrong_answer=chosen,
            )
        if chosen:
            progress_rows.append({
                "question_id": q["id"],
                "university_id": track.get("university_id", "general"),
                "level": track.get("level", "B2"),
                "category": "Listening",
                "is_correct": is_correct,
            })
        per_question.append({
            "question_id": q["id"],
            "chosen_answer": chosen,
            "is_correct": is_correct,
            "correct_answer": q.get("correct_answer"),
            "explanation_tr": q.get("explanation_tr", ""),
        })

    if progress_rows:
        record_question_answers(uid, progress_rows)

    total = len(sorular)
    score = round((correct_count / total) * 100, 1)
    attempt_id = save_exam_attempt(
        user_id=uid,
        university_id=track.get("university_id", "general"),
        level=track.get("level", "B2"),
        score=score,
        total_questions=total,
        correct_count=correct_count,
        duration_seconds=duration_seconds,
        answers=answers,
        created_at=created_at,
    )

    return {
        "attempt_id": attempt_id,
        "track_id": track.get("id"),
        "score": score,
        "total_questions": total,
        "correct_count": correct_count,
        "wrong_count": total - correct_count,
        "per_question": per_question,
    }


@app.post("/api/listening/answer")
def listening_answer_endpoint(req: ListeningAnswerRequest, request: Request):
    """
    Dinlemede verilen tek bir cevabı işler: yanlışsa Hata Kasası'na yazar, doğruysa kasadan düşer.
    Eskiden bu iş /api/exam/submit'e gönderiliyordu; dinleme soruları orada tanınmadığı için
    yanlış kasaya hiç düşmüyor, üstüne %0'lık sahte bir deneme kaydı açılıyordu.
    """
    uid = _current_user_id(request)
    q = _listening_question_map().get(req.question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Dinleme sorusu bulunamadı.")
    _record_study(request)
    chosen = req.chosen_answer.upper()
    is_correct = check_answer(q, chosen)
    if is_correct:
        resolve_mistake(uid, q["id"])
    else:
        record_mistake(
            user_id=uid,
            question_id=q["id"],
            university_id=q["university_id"],
            level=q["level"],
            category="Listening",
            wrong_answer=chosen,
        )
    return {"question_id": q["id"], "is_correct": is_correct, "correct_answer": q.get("correct_answer"),
            "explanation_tr": q.get("explanation_tr", "")}


WRITING_PDF_MAX_BYTES = 10 * 1024 * 1024
WRITING_PDF_MAX_PAGES = 10


@app.post("/api/writing/extract-pdf")
async def writing_extract_pdf_endpoint(request: Request, file: UploadFile = File(...), _=Depends(rate_limit_ai_writing)):
    _current_user_id(request)
    """Writing için yüklenen PDF'ten metni çıkarır. Yalnızca PDF kabul edilir; fotoğraflar tarayıcıda okunur.
    Dosya diske yazılmaz ve saklanmaz."""
    require_current_user(request)
    content = await file.read(WRITING_PDF_MAX_BYTES + 1)
    if len(content) > WRITING_PDF_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Dosya en fazla 10 MB olabilir.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="Yalnızca PDF veya fotoğraf (JPG, PNG, WEBP) yükleyebilirsiniz.")
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise HTTPException(status_code=422, detail="Şifreli PDF okunamıyor. Şifresiz bir PDF ya da sayfanın fotoğrafını yükleyin.")
        pages = reader.pages
        if len(pages) > WRITING_PDF_MAX_PAGES:
            raise HTTPException(status_code=422, detail=f"PDF en fazla {WRITING_PDF_MAX_PAGES} sayfa olabilir.")
        text = "\n".join((p.extract_text() or "") for p in pages)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=422, detail="PDF okunamadı. Dosya bozuk olabilir; başka bir PDF ya da sayfanın fotoğrafını deneyin.")
    lines = [" ".join(line.split()) for line in text.replace("\r", "\n").split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()[:20000]
    if len(re.findall(r"[A-Za-z]{2,}", cleaned)) < 5:
        raise HTTPException(
            status_code=422,
            detail="Bu PDF'te seçilebilir metin yok (taranmış belge olabilir). Sayfanın fotoğrafını yükleyin ya da metni yazın.",
        )
    return {"text": cleaned, "pages": len(pages), "word_count": len(re.findall(r"\b[A-Za-z0-9'-]+\b", cleaned))}


# Değerlendirme hakkı harcanması için gereken en az kelime: daha kısa metin modele gönderilmez
# (sabit "çok kısa" geri bildirimi döner), öğrencinin günlük hakkı da gitmez.
WRITING_MIN_WORDS_FOR_QUOTA = 30
SPEAKING_MIN_WORDS_FOR_QUOTA = 10


def _ai_quota(uid: int, kind: str) -> Dict[str, Any]:
    """Günlük yapay zeka hakkından bir tane harcar; hak dolmuşsa 429 döner."""
    status_ = consume_ai_quota(uid, kind)
    if not status_["allowed"]:
        raise HTTPException(status_code=429, detail=ai_limit_message(kind, status_["limit"]))
    status_.pop("allowed", None)
    return status_


@app.get("/api/ai/quota")
def ai_quota_status(request: Request):
    """Öğrencinin bugünkü writing/speaking değerlendirme hakları."""
    uid = _current_user_id(request)
    return {"writing": get_ai_usage(uid, "writing"), "speaking": get_ai_usage(uid, "speaking")}


# ---------------- Arka plan yazma değerlendirmesi ----------------
# EVREN çağrısı 38-60 saniye sürüyor (ölçüm notu: backend/evren.py). Bu süreyi isteğin İÇİNDE
# beklemek iki somut zarar veriyordu:
#   1. Webde öğrenci bir dakika boyunca donmuş bir ekrana bakıyordu (static/js/writing_ai.js'te
#      zaman aşımı yok, buton kilitli kalıyordu).
#   2. Mobil istemci isteği 5 saniyede kesiyordu (mobile/lib/services/api_service.dart) ve EVREN
#      sonucuna ASLA ulaşamıyordu; sunucu işi tamamladığı için öğrencinin GÜNLÜK HAKKI harcanmış,
#      karşılığında zayıf yerel puan gösterilmiş oluyordu.
# Çözüm: kural tabanlı puan HEMEN döner, EVREN çağrısı ayrı bir daemon iş parçacığında sürer ve
# istemci sonucu /api/writing/evaluation/{id} ile sorar.
#
# NEDEN ThreadPoolExecutor DEĞİL: executor'un kuyruğu sınırsız (queue.SimpleQueue, maxsize yok), yani
# "kuyruk dolarsa reddet" diye bir şey yok; ayrıca işçileri daemon değil ve atexit onları join ediyor,
# bu yüzden uçan bir 90 saniyelik çağrı sürecin kapanmasını geciktirir. Projenin kendi deseni daemon
# iş parçacığı (backend/backup.py, backend/monitoring.py) ve sınır burada AÇIK bir sayaç.
# NEDEN asyncio DEĞİL: bu projede bütün uçlar senkron "def"; tek bir ucu async yapmak içindeki her
# veritabanı çağrısını run_in_threadpool ile sarmayı gerektirirdi. Kazancı da yok: kendi daemon
# parçacıklarımız anyio'nun 40 jetonundan hiçbirini tutmuyor (tutan şey FastAPI BackgroundTasks olurdu).
EVREN_AZAMI_ESZAMANLI = 4
# KÜRESEL GÜNLÜK ÇAĞRI TAVANI. Diğer bütün sınırlar kullanıcı ya da IP başına: günlük hak 20
# (ai_quota.py), POST kovası 10/60 sn, eşzamanlı iş 4. Hiçbiri TOPLAM harcamayı sınırlamıyordu;
# çok sayıda hesapla dört yuvayı gün boyu dolu tutmak mümkündü. Proje bu deseni e-posta için
# zaten uyguluyor (get_email_budget); burada da aynı mantık.
# Tavan aşılınca EVREN çağrılmaz, öğrenci kural tabanlı puan alır ve yöneticiye bir kez haber verilir.
EVREN_GUNLUK_AZAMI = max(0, int(os.getenv("EVREN_DAILY_MAX_CALLS", "400") or 0))
# İşçi BAŞLADIKTAN sonra bu süreyi aşarsa değerlendirme bayat sayılır. EVREN'in kendi zaman aşımı
# 90 saniye; pay bırakılıyor ki yavaş ama BAŞARILI bir yanıt son anda yazılabilsin.
EVREN_BAYATLIK_SN = 150
# Testler bunu False yapar: iş isteğin içinde sırayla koşar, böylece hiçbir test zamanlamaya bağlı
# değildir. Üretimde True. Modül düzeyinde, çünkü startup_event testlerde hiç çalışmıyor
# (TestClient bağlam yöneticisi olmadan kuruluyor, lifespan tetiklenmiyor).
EVREN_ARKA_PLAN = True

_evren_sayac_kilidi = threading.Lock()
_evren_aktif = 0


_evren_tavan_uyarisi = {"gun": ""}


def _evren_gun_basi_utc() -> str:
    """Günlük tavanın penceresi, günlük hakla AYNI gün tanımını kullanır (Türkiye, UTC+3;
    bkz. ai_quota.TURKEY_TZ). started_at UTC yazıldığı için sınır UTC'ye çevrilir."""
    tr = timezone(timedelta(hours=3))
    gun_basi = datetime.now(tr).replace(hour=0, minute=0, second=0, microsecond=0)
    return gun_basi.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _evren_gunluk_tavan_asildi() -> bool:
    """Küresel günlük çağrı tavanı doldu mu. Dolduysa EVREN çağrılmaz; öğrenci kural tabanlı
    puanını alır ve yöneticiye GÜNDE BİR KEZ haber verilir."""
    if not EVREN_GUNLUK_AZAMI:
        return False  # 0 ya da tanımsız: tavan kapalı
    try:
        sayi = writing_evaluations_started_since(_evren_gun_basi_utc())
    except Exception:
        # Sayaç okunamadıysa özelliği kapatmıyoruz: ölçüm arızası yüzünden bütün öğrencileri
        # kural tabanlı puana düşürmek, tavanı bir gün aşmaktan daha kötü.
        _mon_log.exception("EVREN günlük sayacı okunamadı")
        return False
    if sayi < EVREN_GUNLUK_AZAMI:
        return False
    gun = _evren_gun_basi_utc()[:10]
    if _evren_tavan_uyarisi["gun"] != gun:
        _evren_tavan_uyarisi["gun"] = gun
        _mon_log.warning("EVREN günlük çağrı tavanı doldu (%s/%s)", sayi, EVREN_GUNLUK_AZAMI)
        try:
            _alert_admin(
                "PrepKampüs: EVREN günlük çağrı tavanı doldu",
                f"Bugün {sayi} yazma değerlendirmesi başlatıldı ve tavan {EVREN_GUNLUK_AZAMI}.\n"
                "Bugünün kalanında kompozisyonlar kural tabanlı puanlanacak.\n"
                "Tavanı EVREN_DAILY_MAX_CALLS ortam değişkeniyle değiştirebilirsin.")
        except Exception:
            _mon_log.exception("EVREN tavan uyarısı gönderilemedi")
    return True


def _evren_yer_ayir() -> bool:
    """Yer varsa ayırır. Geri basınç KUYRUKTA değil kabulde: yer yoksa iş hiç başlamaz, öğrenci kural
    tabanlı puanını hemen alır. Kapasite: 4 x ~45 saniye, yani sürekli ~5 kompozisyon/dakika."""
    global _evren_aktif
    with _evren_sayac_kilidi:
        if _evren_aktif >= EVREN_AZAMI_ESZAMANLI:
            return False
        _evren_aktif += 1
        return True


def _evren_yer_birak() -> None:
    global _evren_aktif
    with _evren_sayac_kilidi:
        _evren_aktif = max(0, _evren_aktif - 1)


def evren_aktif_is_sayisi() -> int:
    with _evren_sayac_kilidi:
        return _evren_aktif


def _istemci_sorgulayabilir(request: Request) -> bool:
    """Sonucu SORABİLEN istemci için EVREN işi başlatılır.

    Sorgulamayan bir istemci (örneğin yayındaki 2.3 mobil sürümü) için iş başlatmak ücretli çağrıyı
    çöpe atmak olur: satır hiç okunmaz, bayatlar, hak da boşa gider. Sürüm numarası yerine istemcinin
    kendi bildirdiği YETENEK kullanılıyor, çünkü mobil sürüm sabiti elle güncelleniyor
    (mobile/lib/app_version.dart) ve yanlış cevap verme riski var."""
    ham = (request.headers.get("X-Client-Features") or "").lower()
    return "writing-poll" in [p.strip() for p in ham.split(",")]


def _evren_isci(eval_id: str, uid: int, essay: str, prompt: str, university: str, level: str) -> None:
    """Tek bir değerlendirmeyi sürdürür. YENİDEN DENEME YOK: kompozisyon metni hiçbir yerde
    saklanmıyor (KVKK taahhüdü), dolayısıyla iş kaybolursa kurtarılamaz.

    İstisna FIRLATMAZ. Arka planda fırlatılan bir istisna @app.exception_handler(Exception) yolundan
    GEÇMEZ; yani hata kaydı, yönetici bildirimi ve Railway logu olmadan tamamen sessiz kalırdı."""
    try:
        mark_writing_evaluation_started(eval_id)
        sonuc = evren.essay_puanla(essay, prompt=prompt, university=university, level=level)
        if not sonuc:
            fail_writing_evaluation(eval_id, "EVREN sonuc dondurmedi")
            return
        kayit = get_writing_evaluation(eval_id, uid)
        if not kayit:
            return  # satır silinmiş (budama ya da hesap silme): yazacak yer yok
        birlesik = dict(kayit["result"])
        # EVREN yalnızca dört ölçüt puanını, CEFR'i, barajı ve Türkçe geri bildirimi ezer.
        # ÖLÇÜLEBİLİR alanlar (kelime/paragraf sayısı, bağlaç ve kelime listeleri) kural
        # tabanlı puanlayıcıdan geldiği gibi kalır: onları kod kesin biliyor, model sayamaz.
        birlesik.update(sonuc)
        finish_writing_evaluation(eval_id, birlesik, scorer="evren")
    except Exception as exc:
        # Hata kaydı ÖNCE: fail_writing_evaluation da veritabanına yazıyor ve o patlarsa
        # (disk dolu, kilit) hatanın kendisi hiçbir yere kaydedilmemiş olurdu.
        try:
            mesaj = f"EVREN yazma değerlendirmesi başarısız: {type(exc).__name__}: {exc}"
            _mon_log.error("EVREN işçisi düştü: %s", _scrub(mesaj, 500))
            event = record_error("server", mesaj, "".join(_traceback.format_exception(
                type(exc), exc, exc.__traceback__)), location="evren_isci", user_id=uid,
                version=app_version())
            send_error_alert(event, "server", mesaj, "evren_isci", _alert_admin)
        except Exception:
            _mon_log.exception("EVREN işçisinin hatası kaydedilemedi")
        try:
            fail_writing_evaluation(eval_id, type(exc).__name__)
        except Exception:
            # Satır 'pending' kalır; açılıştaki süpürme ve bayatlık denetimi onu yine kapatır.
            _mon_log.exception("Değerlendirme 'failed' işaretlenemedi")
    finally:
        _evren_yer_birak()


def _evren_isi_baslat(eval_id: str, uid: int, req: "EssayEvaluateRequest") -> None:
    args = (eval_id, uid, req.essay, req.prompt or "", req.university_id or "general", req.level or "B2")
    if EVREN_ARKA_PLAN:
        threading.Thread(target=_evren_isci, args=args, name="prepmaster-evren", daemon=True).start()
    else:
        _evren_isci(*args)


def _degerlendirme_bayat_mi(kayit: Dict[str, Any]) -> bool:
    """Yaşı created_at ile DEĞİL started_at ile ölçüyoruz: iş sıraya girip beklemiş olabilir ve o süre
    zaman aşımı sayılmamalı. started_at yoksa (iş hiç başlamadıysa) created_at'e düşüyoruz."""
    ham = kayit.get("started_at") or kayit.get("created_at")
    if not ham:
        return False
    try:
        t = datetime.strptime(str(ham)[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return (datetime.now(timezone.utc) - t).total_seconds() > EVREN_BAYATLIK_SN


def _degerlendirme_yaniti(kayit: Dict[str, Any], uid: int) -> Dict[str, Any]:
    """Satırdan istemcinin okuyacağı yanıtı kurar. daily_quota HER ZAMAN veritabanından tazelenir;
    result_json içinde taşınsaydı öğrenci saatler önceki 'kalan hak' sayısını görürdü."""
    durum = kayit["status"]
    if durum == "pending" and _degerlendirme_bayat_mi(kayit):
        fail_writing_evaluation(kayit["id"], "zaman asimi")
        durum = "failed"
    out = dict(kayit["result"])
    out["status"] = durum
    out["scorer"] = kayit["scorer"] if durum == "done" else "rules"
    out["evaluation_id"] = kayit["id"]
    out["evren_pending"] = durum == "pending"
    out["daily_quota"] = get_ai_usage(uid, "writing")
    return out


@app.post("/api/writing/evaluate")
def evaluate_essay_endpoint(req: EssayEvaluateRequest, request: Request, _=Depends(rate_limit_ai_writing)):
    # Giriş zorunlu: değerlendirme dış dil modeline bağlı ve her istek ücretli.
    uid = _current_user_id(request)
    yeterince_uzun = len(re.findall(r"\b[A-Za-z0-9'-]+\b", req.essay)) >= WRITING_MIN_WORDS_FOR_QUOTA
    # Hak HER istekte tam bir kez harcanır; bekleyen bir değerlendirmenin varlığı bunu değiştirmez ve
    # başarısızlıkta İADE YAPILMAZ. Bu, EVREN'den önceki davranışın aynısı (test_ai_quota.py bunu
    # kilitliyor) ve bilerek böyle: iade eklemek günlük sayacı gece yarısını aşan işlerde yanlış güne
    # yazma riskini de getiriyor.
    if yeterince_uzun:
        quota = _ai_quota(uid, "writing")
    else:
        quota = get_ai_usage(uid, "writing")

    # Kural tabanlı puanlayıcı ÖLÇÜLEBİLİR alanların tamamını üretir (kelime ve paragraf sayısı,
    # ortalama cümle uzunluğu, bağlaç/akademik/gayri resmi kelime listeleri). Öğrenci bu sonucu
    # anında görür; EVREN gelirse dört ölçüt puanı, CEFR, baraj ve Türkçe geri bildirim güncellenir.
    result = _evaluate_essay(req, request)
    result["scorer"] = "rules"
    result["evaluation_id"] = None
    result["evren_pending"] = False

    # SATIR, EVREN işi başlatılmasa bile açılır. Sebebi: tam deneme sınavında yazma puanı artık
    # SUNUCUDAN okunuyor (bkz. /api/exam/full/submit) ve kimlik verilmezse o bölüm hiç
    # puanlanmıyor. Yani evaluation_id "EVREN var mı" sorusunun değil, "puan sunucuda duruyor mu"
    # sorusunun cevabı. 30 kelimenin altında satır açılmaz: EVREN de çağrılmıyor, hak da gitmiyor
    # ve o yol farklı alanlar döndürüyor (feedback_summary_tr var, avg_sentence_length yok).
    if yeterince_uzun:
        # EVREN işi YALNIZCA beşi birlikte sağlanırsa başlar. Sıra önemli: yer ayırma EN SONDA,
        # yoksa önceki koşullardan biri elediğinde yuva boşuna tutulmuş olurdu.
        #   evren.yapilandirildi()        -> anahtar yoksa çağrı ağa hiç çıkmıyor.
        #   _istemci_sorgulayabilir       -> sonucu sormayacak istemci için ücretli çağrı çöpe gider.
        #   has_pending_writing_...       -> kullanıcı başına eşzamanlı sınır 1; bir kullanıcı dört
        #                                    yuvanın hepsini tutup diğerlerini açlıkta bırakmasın.
        #   _evren_gunluk_tavan_asildi    -> küresel maliyet tavanı.
        #   _evren_yer_ayir()             -> eşzamanlı iş sınırı.
        basladi = (evren.yapilandirildi() and _istemci_sorgulayabilir(request)
                   and not has_pending_writing_evaluation(uid)
                   and not _evren_gunluk_tavan_asildi()
                   and _evren_yer_ayir())
        eval_id = _uuid.uuid4().hex
        try:
            create_writing_evaluation(eval_id, uid, result,
                                      status="pending" if basladi else "done")
            prune_writing_evaluations(uid)
        except Exception:
            if basladi:
                _evren_yer_birak()
            raise
        result["evaluation_id"] = eval_id
        if basladi:
            result["evren_pending"] = True
            try:
                _evren_isi_baslat(eval_id, uid, req)
            except Exception:
                # İş parçacığı HİÇ başlamadıysa (örneğin işletim sistemi parçacık vermedi)
                # ayrılan yer sızmasın ve satır sonsuza kadar 'pending' kalmasın.
                # _evren_isci kendi içinde yeri bırakıyor; buraya ancak start() patlarsa düşülür.
                _evren_yer_birak()
                fail_writing_evaluation(eval_id, "is baslatilamadi")
                result["evren_pending"] = False
                _mon_log.exception("EVREN iş parçacığı başlatılamadı")

    result["daily_quota"] = quota
    return result


@app.get("/api/writing/evaluation/{evaluation_id}")
def writing_evaluation_status_endpoint(evaluation_id: str, request: Request,
                                       _=Depends(rate_limit_ai_writing_status)):
    """Arka plan değerlendirmesinin durumu. Sahiplik SQL'in WHERE'inde (id + user_id); başkasının
    değerlendirmesi ile olmayan bir kimlik AYNI 404'ü verir, yani varlık bilgisi sızmaz."""
    uid = _current_user_id(request)
    if not re.fullmatch(r"[a-f0-9]{8,64}", evaluation_id or ""):
        raise HTTPException(status_code=404, detail="Değerlendirme bulunamadı.")
    kayit = get_writing_evaluation(evaluation_id, uid)
    if not kayit:
        raise HTTPException(status_code=404, detail="Değerlendirme bulunamadı.")
    return _degerlendirme_yaniti(kayit, uid)


def _evaluate_essay(req: EssayEvaluateRequest, request: Request) -> Dict[str, Any]:
    _record_study(request)
    import re
    text = req.essay.strip()
    words = re.findall(r"\b[A-Za-z0-9'-]+\b", text)
    word_count = len(words)
    
    if word_count < 30:
        return {
            "overall_score": 25,
            "estimated_cefr": "A1/A2",
            "word_count": word_count,
            "paragraph_count": 1,
            "is_passing": False,
            "task_achievement_score": 8,
            "coherence_cohesion_score": 6,
            "lexical_resource_score": 6,
            "grammatical_range_score": 5,
            "feedback_summary_tr": "Yazılan metin üniversite sınavı için çok kısa. En az 200-250 kelimelik bir akademik kompozisyon gereklidir.",
            "strengths_tr": ["Denemeye başlanmış olması."],
            "improvements_tr": [
                "Giriş, en az 2 gelişme ve 1 sonuç paragrafı oluşturun.",
                "Kelime sayısını en az 250 seviyesine çıkarın.",
                "Fikirlerinizi 'For example', 'Consequently' gibi bağlaçlarla destekleyin."
            ],
            "detected_transitions": [],
            "detected_academic_words": [],
            "informal_words_found": []
        }
        
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    para_count = len(paragraphs)
    
    # 1. Task Achievement (max 25)
    # Target: 250-400 words, at least 3-4 paragraphs, clear intro/conclusion
    ta_score = 0
    if word_count >= 250:
        ta_score += 15
    elif word_count >= 180:
        ta_score += 10
    elif word_count >= 120:
        ta_score += 6
    else:
        ta_score += 3
        
    if para_count in [3, 4, 5]:
        ta_score += 7
    elif para_count >= 2:
        ta_score += 4
    else:
        ta_score += 2
        
    # Check intro stance markers
    first_para = paragraphs[0].lower() if paragraphs else ""
    has_thesis = any(phrase in first_para for phrase in ["in my opinion", "this essay will", "i believe", "in my view", "it is argued", "firstly", "two main"])
    if has_thesis:
        ta_score += 3
    ta_score = min(25, max(5, ta_score))
    
    # 2. Coherence & Cohesion (max 25)
    transitions_catalog = [
        "furthermore", "moreover", "in addition", "additionally", "consequently",
        "as a result", "therefore", "thus", "on the other hand", "in contrast",
        "nevertheless", "nonetheless", "firstly", "secondly", "thirdly",
        "for instance", "for example", "to illustrate", "in conclusion", "to sum up",
        "in particular", "specifically", "subsequently", "despite", "although"
    ]
    text_lower = text.lower()
    found_transitions = [t for t in transitions_catalog if t in text_lower]
    cc_score = min(25, max(6, len(found_transitions) * 3 + (5 if para_count >= 3 else 0)))
    
    # 3. Lexical Resource (max 25)
    academic_keywords = [
        "significant", "significantly", "demonstrate", "illustrate", "crucial",
        "essential", "fundamental", "mitigate", "phenomenon", "consequence",
        "substantial", "implement", "perspective", "evident", "facilitate",
        "comprehensive", "implication", "predominant", "indicate", "perception",
        "correlation", "diminish", "enhance", "advocate", "prevalent", "framework",
        "infrastructure", "inevitable", "profound", "diversity", "sustainable"
    ]
    found_academic = [w for w in academic_keywords if w in text_lower]
    
    informal_keywords = ["a lot of", "lots of", "gonna", "wanna", "kids", "stuff", "thing", "really good", "bad", "huge"]
    found_informal = [w for w in informal_keywords if w in text_lower]
    
    lex_score = min(25, max(6, 8 + len(found_academic) * 2 - len(found_informal) * 2))
    
    # 4. Grammatical Range & Accuracy (max 25)
    sentences = re.split(r"[.!?]+", text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 3]
    avg_sentence_len = round(word_count / max(len(sentences), 1), 1)
    
    complex_connectors = ["although", "whereas", "while", "even though", "since", "unless", "provided that", "because"]
    found_complex = sum(1 for c in complex_connectors if c in text_lower)
    
    # Passive indicators
    passive_markers = ["is considered", "are considered", "was found", "were found", "has been", "have been", "is believed", "can be seen", "be implemented"]
    has_passive = sum(1 for p in passive_markers if p in text_lower)
    
    grammar_score = 10
    if 12 <= avg_sentence_len <= 26:
        grammar_score += 6
    if found_complex >= 2:
        grammar_score += 5
    if has_passive >= 1:
        grammar_score += 4
    grammar_score = min(25, max(6, grammar_score))
    
    overall = ta_score + cc_score + lex_score + grammar_score
    
    if overall >= 85:
        cefr = "C1 (Mastery)"
    elif overall >= 70:
        cefr = "B2 (Vantage - Hazırlık Muafiyet Barajı)"
    elif overall >= 55:
        cefr = "B1 (Threshold)"
    else:
        cefr = "A2 (Elementary)"
        
    is_passing = overall >= 65
    
    strengths = []
    if ta_score >= 18:
        strengths.append(f"Gelişmiş kelime hacmi ({word_count} kelime) ve net kompozisyon yapısı.")
    if found_transitions:
        strengths.append(f"Geçiş bağlaçlarının zengin kullanımı ({', '.join(found_transitions[:4])} vb.).")
    if found_academic:
        strengths.append(f"Akademik kelime dağarcığı kullanımı ({', '.join(found_academic[:4])}).")
    if found_complex >= 2:
        strengths.append("Bileşik ve karmaşık cümle yapıları (complex sentence structures).")
    if not strengths:
        strengths.append("Temel fikir akışı sağlanmış.")
        
    improvements = []
    if word_count < 220:
        improvements.append(f"Kelime sayısı hedefin altında ({word_count}/250). Argümanlarınızı örnek ve nedenlerle genişletin.")
    if para_count < 4:
        improvements.append("Paragraf ayrımını belirginleştirin (Giriş, 2 Gelişme, 1 Sonuç).")
    if not has_thesis:
        improvements.append("Giriş paragrafının sonuna açık bir Tez Cümlesi (Thesis Statement) ekleyin.")
    if len(found_transitions) < 4:
        improvements.append("Paragraflar ve fikirler arasında 'Furthermore', 'Consequently', 'On the contrary' gibi akademik bağlaçlar kullanın.")
    if found_informal:
        improvements.append(f"Resmi olmayan ifadelerden kaçının ({', '.join(found_informal)} yerine akademik alternatifler seçin).")
    if not improvements:
        improvements.append("Zaman kiplerini ve özne-yüklem uyumunu (subject-verb agreement) kontrol ederek C2 düzeyine yaklaşabilirsiniz.")
        
    return {
        "overall_score": overall,
        "estimated_cefr": cefr,
        "is_passing": is_passing,
        "word_count": word_count,
        "paragraph_count": para_count,
        "avg_sentence_length": avg_sentence_len,
        "task_achievement_score": ta_score,
        "coherence_cohesion_score": cc_score,
        "lexical_resource_score": lex_score,
        "grammatical_range_score": grammar_score,
        "detected_transitions": found_transitions,
        "detected_academic_words": found_academic,
        "informal_words_found": found_informal,
        "strengths_tr": strengths,
        "improvements_tr": improvements
    }

@app.post("/api/exam/submit")
def submit_exam(req: ExamSubmitRequest, request: Request):
    uid = _current_user_id(request)
    _record_study(request)
    q_map = _all_question_map()
    correct_count = 0
    results_detail = []
    category_times = {} # category -> list of seconds
    
    question_times = req.question_times or {}
    answers = {k: v for k, v in req.answers.items() if v}

    # Puanın paydası: gösterilen sorular (verildiyse), yoksa cevaplananlar.
    presented = [qid for qid in (req.question_ids or list(answers.keys())) if qid in q_map]
    presented = list(dict.fromkeys(presented + [qid for qid in answers if qid in q_map]))
    if not presented:
        # Tanınan soru yoksa (ör. dinleme soruları) sahte bir %0 deneme kaydı açma.
        raise HTTPException(status_code=400, detail="Gönderilen cevaplar tanınan bir soruya ait değil.")

    progress_rows = []
    for q_id in presented:
        q = q_map[q_id]
        chosen_key = answers.get(q_id)

        is_correct = check_answer(q, chosen_key)
        if chosen_key:
            progress_rows.append({"question_id": q_id, "university_id": q.get("university_id"), "level": q.get("level"),
                                  "category": q.get("category"), "is_correct": is_correct})
        time_spent = question_times.get(q_id, 0)
        category = q.get("category", "General")
        
        if category not in category_times:
            category_times[category] = []
        if time_spent > 0:
            category_times[category].append(time_spent)
            
        if is_correct:
            correct_count += 1
            # If resolved in mistake practice or regular test
            resolve_mistake(uid, q_id)
        elif chosen_key:
            # Save into mistake vault (boş bırakılan soru kasaya yazılmaz, ama yanlış sayılır)
            record_mistake(
                user_id=uid,
                question_id=q_id,
                university_id=q.get("university_id", req.university_id),
                level=q.get("level", req.level),
                category=category,
                wrong_answer=chosen_key
            )
            
        # Köşeli parantez YERİNE .get(): çoktan seçmeli olmayan soru tipleri (kısa cevap,
        # eşleştirme) options taşımıyor. Tek bir KeyError bütün sınav gönderimini 500'e
        # düşürür ve öğrenci sınavın tamamını kaybeder.
        detay = {
            "question_id": q_id,
            "category": category,
            "level": q.get("level", req.level),
            "question_text": q.get("question", ""),
            "chosen_answer": chosen_key,
            "correct_answer": q.get("correct_answer"),
            "is_correct": is_correct,
            "time_spent": time_spent,
            "explanation_tr": q.get("explanation_tr", ""),
        }
        # options yoksa anahtarı hiç koyma: istemcideki "options yok" koruması
        # (app.js, exam.js) tam olarak bu koşula bakıyor.
        if isinstance(q.get("options"), list):
            detay["options"] = q["options"]
        results_detail.append(detay)
    
    record_question_answers(uid, progress_rows)
    total_answered = len(presented)
    score_percentage = round((correct_count / max(total_answered, 1)) * 100, 1)
    avg_time = round(req.duration_seconds / max(total_answered, 1), 1) if total_answered > 0 else 0
    
    # Calculate category time summary
    cat_summary = {}
    for cat, times in category_times.items():
        if times:
            cat_summary[cat] = {
                "avg_seconds": round(sum(times) / len(times), 1),
                "total_seconds": sum(times),
                "question_count": len(times)
            }
            
    # Find slowest and fastest questions
    timed_questions = [(q["question_id"], q["time_spent"]) for q in results_detail if q["time_spent"] > 0]
    slowest_q = max(timed_questions, key=lambda x: x[1]) if timed_questions else None
    fastest_q = min(timed_questions, key=lambda x: x[1]) if timed_questions else None
    time_traps = [q for q in results_detail if q["time_spent"] >= 90]
    
    attempt_id = save_exam_attempt(
        user_id=uid,
        university_id=req.university_id,
        level=req.level,
        score=score_percentage,
        total_questions=total_answered,
        correct_count=correct_count,
        duration_seconds=req.duration_seconds,
        answers=req.answers
    )
    
    return {
        "attempt_id": attempt_id,
        "score": score_percentage,
        "total_questions": total_answered,
        "correct_count": correct_count,
        "wrong_count": total_answered - correct_count,
        "duration_seconds": req.duration_seconds,
        "time_analytics": {
            "avg_time_per_question": avg_time,
            "category_summary": cat_summary,
            "slowest_question": {"id": slowest_q[0], "seconds": slowest_q[1]} if slowest_q else None,
            "fastest_question": {"id": fastest_q[0], "seconds": fastest_q[1]} if fastest_q else None,
            "time_traps_count": len(time_traps)
        },
        "details": results_detail
    }

# --- Mistake Vault Endpoints ---
@app.get("/api/mistakes")
def get_mistake_vault(request: Request, is_resolved: bool = False):
    mistakes = get_mistakes(_current_user_id(request), is_resolved=is_resolved)
    q_map = _all_question_map()
    
    enriched = []
    for m in mistakes:
        q = q_map.get(m["question_id"])
        if q:
            item = dict(m)
            item["question_details"] = q
            enriched.append(item)
    return enriched

@app.post("/api/mistakes/{question_id}/resolve")
def resolve_mistake_endpoint(question_id: str, request: Request):
    resolve_mistake(_current_user_id(request), question_id)
    return {"status": "ok", "question_id": question_id}

class PracticeAnswerRequest(BaseModel):
    question_id: str = Field(..., max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    chosen_answer: str = Field(..., max_length=5, pattern=r"^[A-Ea-e]$")

@app.post("/api/practice/answer")
def practice_answer_endpoint(req: PracticeAnswerRequest, request: Request):
    """
    Kur alıştırmalarında verilen tekil cevabı işler:
    Yanlışsa Hata Defterine (Mistake Vault) kaydeder, doğruysa kasadan çözer.
    """
    uid = _current_user_id(request)
    q = _all_question_map().get(req.question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Alıştırma sorusu bulunamadı.")
    _record_study(request)
    chosen = req.chosen_answer.upper()
    is_correct = check_answer(q, chosen)
    record_question_answers(uid,[{"question_id": q["id"], "university_id": q.get("university_id"), "level": q.get("level"),
                                   "category": q.get("category"), "is_correct": is_correct}])
    if is_correct:
        resolve_mistake(uid, q["id"])
    else:
        record_mistake(
            user_id=uid,
            question_id=q["id"],
            university_id=q.get("university_id", "general"),
            level=q.get("level", "B2"),
            category=q.get("category", "Grammar"),
            wrong_answer=chosen,
        )
    return {"question_id": q["id"], "is_correct": is_correct, "correct_answer": q.get("correct_answer"),
            "explanation_tr": q.get("explanation_tr", "")}

@app.delete("/api/mistakes/{question_id}")
def delete_mistake_endpoint(question_id: str, request: Request):
    delete_mistake(_current_user_id(request), question_id)
    return {"status": "ok", "question_id": question_id}

@app.get("/api/exam/history")
def exam_history(request: Request):
    return get_exam_history(_current_user_id(request))

@app.get("/api/stats")
def get_overall_stats(request: Request):
    uid = _current_user_id(request)
    profile = get_profile(uid)
    history = get_exam_history(uid, limit=50)
    vocab_progress = get_vocab_progress(uid)
    unresolved_mistakes = get_mistake_count(uid)
    
    mastered_vocab = sum(1 for status in vocab_progress.values() if status == "mastered")
    total_vocab = len(vocabulary_data)
    
    total_exams = len(history)
    avg_score = round(sum(h["score"] for h in history) / total_exams, 1) if total_exams > 0 else 0
    
    return {
        "profile": profile,
        "mastered_vocab": mastered_vocab,
        "total_vocab": total_vocab,
        "unresolved_mistakes": unresolved_mistakes,
        "total_exams_taken": total_exams,
        "average_exam_score": avg_score,
        "recent_exams": history[:5]
    }

DASHBOARD_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
TR_WEEKDAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
JOURNEY_READY_PCT = 70


def _istanbul_today_date():
    return (datetime.now(timezone.utc) + timedelta(hours=3)).date()


def _day_completed(row: Optional[Dict[str, Any]]) -> bool:
    """Bir gün tamam sayılır: kelime ve soru hedefi tutturulduysa (geçmiş günler için yeniden hesaplanabilir)."""
    if not row:
        return False
    return row["vocab_reviews"] >= row["vocab_target"] and row["questions_answered"] >= row["question_target"]


def _build_daily(uid, lvl, sections, by_cat, progress, levels, unresolved) -> Dict[str, Any]:
    """Günlük görevler: yalnız seviye tespitinden sonra açılır.
    Görevler kura göre hedeflenir; ilerleme = görev serisi, son 7 gün ve kur yolculuğu."""
    placement = get_placement_result(uid)
    if not placement:
        return {"locked": True, "placement": None, "tasks": []}

    activity = get_daily_activity(uid, days=60)
    today = _istanbul_today_date()
    row = activity.get(today.isoformat())
    targets = daily_targets_for(lvl)
    vocab_target = row["vocab_target"] if row else targets["vocab"]
    question_target = row["question_target"] if row else targets["questions"]
    vocab_done = row["vocab_reviews"] if row else 0
    answered = row["questions_answered"] if row else 0
    resolved_today = row["mistakes_resolved"] if row else 0

    tasks = [{
        "id": "vocab", "icon": "layers", "xp": 10,
        "title": f"{vocab_target} kelime tekrarı", "subtitle": "Kelime kartlarında öğrendim/tekrar de",
        "done": min(vocab_done, vocab_target), "target": vocab_target,
        "action": {"type": "tab", "tab": "flashcards"},
    }, {
        "id": "questions", "icon": "target", "xp": 15,
        "title": f"Günün soru hedefi: {question_target} soru", "subtitle": "Pratik ya da denemede çözdüğün her soru sayılır",
        "done": min(answered, question_target), "target": question_target,
        "action": {"type": "quick"},
    }]
    if sections:
        weakest = min(sections, key=lambda x: (x["correct"] / x["total"] if x["total"] else 1, -x["total"]))
        cat_ids = {q["id"] for q in by_cat[weakest["category"]]}
        done_today = sum(1 for qid in cat_ids if progress.get(qid, {}).get("today"))
        n = min(10, weakest["total"])
        tasks.insert(1, {
            "id": "weakest", "icon": "trending-up", "xp": 15,
            "title": f"{lvl} {weakest['category']} · {n} soru", "subtitle": "En zayıf bölümün; bugün buna odaklan",
            "done": min(done_today, n), "target": n,
            "action": {"type": "practice", "category": weakest["category"], "level": lvl},
        })
    if unresolved or resolved_today:
        k = min(5, unresolved + resolved_today)
        tasks.append({
            "id": "mistakes", "icon": "shield-alert", "xp": 10,
            "title": f"Hata Kasası'ndan {k} soru", "subtitle": "Yanlışlarını tekrar çözüp kasadan çıkar",
            "done": min(resolved_today, k), "target": k,
            "action": {"type": "tab", "tab": "mistakes"},
        })

    tasks_done = sum(1 for t in tasks if t["done"] >= t["target"])
    xp_today = sum(t["xp"] for t in tasks if t["done"] >= t["target"]) + (20 if tasks_done == len(tasks) else 0)
    # Tamamlanan görevlerin XP'si deftere (gün + görev başına bir kez; tekrar çağrı yeniden yazmaz).
    for t in tasks:
        if t["done"] >= t["target"]:
            award_xp(uid, "task", f"{today.isoformat()}:{t['id']}", t["xp"])
    if tasks and tasks_done == len(tasks):
        award_xp(uid, "task_bonus", today.isoformat(), 20)

    # Görev serisi: hedefleri tutturulan ardışık günler (bugün henüz tamamlanmadıysa dünden geriye)
    day = today if _day_completed(row) else today - timedelta(days=1)
    streak = 0
    while _day_completed(activity.get(day.isoformat())):
        streak += 1
        day -= timedelta(days=1)

    week = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        r = activity.get(d.isoformat())
        week.append({
            "day": d.isoformat(), "label": TR_WEEKDAYS[d.weekday()], "today": i == 0,
            "completed": _day_completed(r), "active": bool(r),
        })

    lv = next((x for x in levels if x["level"] == lvl), {"total": 0, "correct": 0})
    pct = round(lv["correct"] / lv["total"] * 100) if lv["total"] else 0
    idx = DASHBOARD_LEVELS.index(lvl)
    next_level = DASHBOARD_LEVELS[idx + 1] if idx + 1 < len(DASHBOARD_LEVELS) else None

    return {
        "locked": False,
        "placement": placement,
        "tasks": tasks,
        "tasks_done": tasks_done,
        "tasks_total": len(tasks),
        "all_done": tasks_done == len(tasks),
        "xp_today": xp_today,
        "streak": streak,
        "completed_days": sum(1 for r in activity.values() if _day_completed(r)),
        "week": week,
        "journey": {
            "level": lvl, "correct": lv["correct"], "total": lv["total"], "pct": pct,
            "ready_pct": JOURNEY_READY_PCT, "next_level": next_level,
            "ready": bool(next_level) and pct >= JOURNEY_READY_PCT,
        },
    }


class PlacementResultRequest(BaseModel):
    level: str = Field(..., pattern=r"^(A1|A2|B1|B2|C1|C2)$")
    mastered: Optional[str] = Field(None, pattern=r"^(A1|A2|B1|B2|C1|C2)$")


@app.post("/api/placement/result")
def save_placement_result_endpoint(req: PlacementResultRequest, request: Request):
    """Seviye tespiti sonucunu hesaba yazar; günlük görevler bundan sonra açılır."""
    uid = _current_user_id(request)
    save_placement_result(uid, req.level, req.mastered)
    return {"status": "ok", "placement": get_placement_result(uid)}




# ---------------- Konu Yolu (seviyeye göre ilerleyen alıştırmalı dersler) ----------------

def _path_start_level(uid: int) -> str:
    """Yolun açık başlangıç seviyesi: seviye tespiti sonucu, yoksa profildeki kur, o da yoksa A1."""
    placement = get_placement_result(uid)
    lvl = (placement or {}).get("level") or (get_profile(uid) or {}).get("current_level") or "A1"
    lvl = str(lvl).upper()
    return lvl if lvl in PATH_LEVELS else "A1"


@app.get("/api/path/overview")
def path_overview(request: Request, level: Optional[str] = None):
    uid = _current_user_id(request)
    progress = get_lesson_progress(uid)
    sel = level.upper() if level else None
    ov = lesson_path.overview(progress, _path_start_level(uid), sel)
    # Konu Yolu'ndaki "Toplam XP" (lesson_progress) ile lig XP'si (xp_events) AYNI sayı değil:
    # tekrar çözülen ders yola tam XP yazar ama lige günde bir kez az yazar, ayrıca günlük
    # tavan var ve telefonun kendi bildirdiği sonuç lige hiç girmez. İki sayı ekranda
    # karşılaştırılabilsin diye lig özeti de buradan gidiyor; ayrı istek gerekmiyor.
    ov["xp"] = league_mod.xp_summary(uid)
    return ov


@app.get("/api/path/topic/{topic_id}")
def path_topic(topic_id: str, request: Request):
    uid = _current_user_id(request)
    t = lesson_path.topics.get(topic_id)
    if not t:
        raise HTTPException(status_code=404, detail="Konu bulunamadı.")
    if not lesson_path.topic_unlocked(get_lesson_progress(uid), _path_start_level(uid), topic_id):
        raise HTTPException(status_code=403, detail="Bu konu henüz kilitli. Önceki dersi tamamla.")
    _record_study(request)
    unit = lesson_path.units[t["_unit"]]
    return {"kind": "topic", "id": topic_id, "level": t["_level"], "title_tr": t["title_tr"],
            "unit_title": unit["title_tr"], "topics": [lesson_path.public_topic(t)]}


@app.get("/api/path/unit/{unit_id}")
def path_unit(unit_id: str, request: Request):
    uid = _current_user_id(request)
    if unit_id not in lesson_path.units:
        raise HTTPException(status_code=404, detail="Ünite bulunamadı.")
    if not lesson_path.unit_unlocked(get_lesson_progress(uid), _path_start_level(uid), unit_id):
        raise HTTPException(status_code=403, detail="Ünite tekrarı, ünitedeki bütün dersler bitince açılır.")
    _record_study(request)
    return lesson_path.unit_bundle(unit_id)


@app.get("/api/path/review")
def path_review(request: Request, level: Optional[str] = None):
    uid = _current_user_id(request)
    lvl = level.upper() if level else None
    if lvl and lvl not in PATH_LEVELS:
        raise HTTPException(status_code=400, detail="Geçersiz seviye.")
    bundle = lesson_path.review_bundle(get_lesson_progress(uid), lvl)
    if not bundle["topics"]:
        raise HTTPException(status_code=404, detail="Tekrar için önce en az bir ders bitir.")
    _record_study(request)
    return bundle


# Alıştırmalar İSTEMCİDE üretiliyor (static/js/path.js buildExercises ve mobilde
# lesson_engine.dart), bu yüzden sunucu bir dersin cevaplarını doğrulayamıyor: hiç
# görmediği bir alıştırmayı puanlayamaz. Tam çözüm üretimin sunucuya taşınması.
# O yapılana kadar en azından ÜST SINIR gerçekçi tutuluyor: her iki üretici de en çok
# 17 alıştırma üretiyor (tek konu 13-14, ünite/tekrar 15-17). Eskiden 60'a kadar
# serbestti, yani {correct: 60, total: 60} kabul ediliyordu.
PATH_AZAMI_ALISTIRMA = 18


# --- Konu Yolu: alıştırmalar SUNUCUDA üretilir ve puanlanır ---
# Mobil 2.3.1 kendi üreticisini kullanmaya devam eder ve aşağıdaki eski
# /api/path/result yolundan sonuç gönderir; bu uçları hiç çağırmaz.

class PathLessonStartRequest(BaseModel):
    node_id: str = Field(..., min_length=3, max_length=40, pattern=r"^[a-z0-9-]+$")
    tts: bool = True


class PathLessonAnswerRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=64, pattern=r"^[a-f0-9-]+$")
    key: int = Field(..., ge=0, le=PATH_AZAMI_ALISTIRMA)
    chosen: Any = None


class PathLessonFinishRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=64, pattern=r"^[a-f0-9-]+$")


def _path_bundle_for(uid: int, node_id: str) -> Dict[str, Any]:
    """Düğümün ders paketini, kilit kontrolleriyle birlikte döndürür."""
    kind = lesson_path.node_kind(node_id)
    if not kind:
        raise HTTPException(status_code=404, detail="Ders bulunamadı.")
    progress = get_lesson_progress(uid)
    start = _path_start_level(uid)
    if kind == "topic":
        t = lesson_path.topics.get(node_id)
        if not lesson_path.topic_unlocked(progress, start, node_id):
            raise HTTPException(status_code=403, detail="Bu konu henüz kilitli.")
        unit = lesson_path.units[t["_unit"]]
        return {"kind": "topic", "id": node_id, "level": t["_level"], "title_tr": t["title_tr"],
                "unit_title": unit["title_tr"], "topics": [lesson_path.public_topic(t)]}
    if kind == "unit":
        if not lesson_path.unit_unlocked(progress, start, node_id):
            raise HTTPException(status_code=403, detail="Ünite tekrarı henüz kilitli.")
        return lesson_path.unit_bundle(node_id)
    suffix = node_id[7:].upper()
    bundle = lesson_path.review_bundle(progress, suffix if suffix in PATH_LEVELS else None)
    if not bundle["topics"]:
        raise HTTPException(status_code=404, detail="Tekrar için önce en az bir ders bitir.")
    return bundle


@app.post("/api/path/lesson/start")
def path_lesson_start(req: PathLessonStartRequest, request: Request):
    """Dersin alıştırmalarını SUNUCUDA üretir, oturumu saklar ve cevapsız kopyayı döner."""
    uid = _current_user_id(request)
    bundle = _path_bundle_for(uid, req.node_id)
    alistirmalar = lesson_exercises.build_exercises(bundle, tts=req.tts)
    if not alistirmalar:
        raise HTTPException(status_code=422, detail="Bu ders için alıştırma üretilemedi.")

    session_id = str(_uuid.uuid4())
    create_path_session(session_id, uid, req.node_id, alistirmalar)
    prune_path_sessions(uid)
    _record_study(request)
    return {
        "session_id": session_id,
        "node_id": req.node_id,
        "kind": bundle.get("kind"),
        "level": bundle.get("level"),
        "title_tr": bundle.get("title_tr"),
        "unit_title": bundle.get("unit_title"),
        "topics": bundle.get("topics", []),
        "total": len(alistirmalar),
        "exercises": [lesson_exercises.public_exercise(e) for e in alistirmalar],
    }


@app.post("/api/path/lesson/answer")
def path_lesson_answer(req: PathLessonAnswerRequest, request: Request):
    """Tek bir alıştırmayı puanlar. İLK yanlış sunucuda işaretlenir."""
    uid = _current_user_id(request)
    oturum = get_path_session(req.session_id, uid)
    if not oturum:
        raise HTTPException(status_code=404, detail="Ders oturumu bulunamadı.")
    if oturum["finished"]:
        raise HTTPException(status_code=409, detail="Bu ders zaten tamamlandı.")

    ex = next((e for e in oturum["exercises"] if e.get("key") == req.key), None)
    if ex is None:
        raise HTTPException(status_code=404, detail="Alıştırma bulunamadı.")

    sonuc = lesson_exercises.grade(ex, req.chosen)
    # Yalnızca İLK deneme puanı belirler (istemcideki firstWrong ile aynı kural).
    if req.key not in oturum["answered_keys"]:
        oturum["answered_keys"].add(req.key)
        if not sonuc["is_correct"]:
            oturum["wrong_keys"].add(req.key)
    update_path_session(req.session_id, oturum["wrong_keys"], oturum["answered_keys"])
    return sonuc


@app.post("/api/path/lesson/finish")
def path_lesson_finish(req: PathLessonFinishRequest, request: Request):
    """Dersi SUNUCUNUN kendi tuttuğu sonuçla kapatır; yıldız ve XP burada hesaplanır."""
    uid = _current_user_id(request)
    oturum = get_path_session(req.session_id, uid)
    if not oturum:
        raise HTTPException(status_code=404, detail="Ders oturumu bulunamadı.")
    if oturum["finished"]:
        raise HTTPException(status_code=409, detail="Bu ders zaten tamamlandı.")

    node_id = oturum["node_id"]
    kind = lesson_path.node_kind(node_id)
    total = len(oturum["exercises"])
    # CEVAPLANMAYAN alıştırma DOĞRU SAYILMAZ. İstemcideki eski kural
    # (correct = total - firstWrong) kalpler bitip ders erken kapandığında
    # cevaplanmamış alıştırmaları da doğru sayıyordu; 14 soruluk derste ilk
    # 3 soruda kalpleri bitiren öğrenci %79 ile iki yıldız alıyordu.
    correct = len(oturum["answered_keys"] - oturum["wrong_keys"])

    if kind == "topic":
        level = lesson_path.topics[node_id]["_level"]
    elif kind == "unit":
        level = lesson_path.units[node_id]["_level"]
    else:
        suffix = node_id[7:].upper()
        level = suffix if suffix in PATH_LEVELS else None

    pct = round(correct * 100 / total) if total else 0
    sonuc = record_lesson_result(uid, node_id, level, correct, total,
                                 lesson_path.xp_for(kind, pct))
    # Lig XP'si yalnız burada (sunucunun puanladığı ders) yazılır; ilk bitiş tam, tekrar günde bir kez az.
    sonuc["league_xp"] = award_lesson_xp(uid, node_id, lesson_path.xp_for(kind, pct),
                                         sonuc.get("first_completion", False), sonuc.get("stars", 0))
    update_path_session(req.session_id, oturum["wrong_keys"], oturum["answered_keys"], finished=True)
    after = get_lesson_progress(uid)
    next_topic = None
    if kind == "topic" and sonuc.get("best_stars"):
        order = lesson_path.topic_order[level]
        i = order.index(node_id)
        if i + 1 < len(order):
            next_topic = order[i + 1]
    # Yanıt biçimi eski /api/path/result ile AYNI: istemcinin sonuç ekranı değişmeden çalışsın.
    return {"status": "ok", **sonuc, "next_topic": next_topic,
            "xp_total": sum(int(p.get("xp_total") or 0) for p in after.values()),
            "correct": correct, "total": total, "percent": pct}


class PathResultRequest(BaseModel):
    node_id: str = Field(..., min_length=3, max_length=40, pattern=r"^[a-z0-9-]+$")
    correct: int = Field(..., ge=0, le=PATH_AZAMI_ALISTIRMA)
    total: int = Field(..., ge=1, le=PATH_AZAMI_ALISTIRMA)


@app.post("/api/path/result")
def path_result(req: PathResultRequest, request: Request):
    """Ders/ünite/tekrar sonucunu kaydeder; yıldız ve XP hesaplar."""
    uid = _current_user_id(request)
    kind = lesson_path.node_kind(req.node_id)
    if not kind:
        raise HTTPException(status_code=404, detail="Ders bulunamadı.")
    progress = get_lesson_progress(uid)
    start = _path_start_level(uid)
    if kind == "topic":
        if not lesson_path.topic_unlocked(progress, start, req.node_id):
            raise HTTPException(status_code=403, detail="Bu konu henüz kilitli.")
        level = lesson_path.topics[req.node_id]["_level"]
    elif kind == "unit":
        if not lesson_path.unit_unlocked(progress, start, req.node_id):
            raise HTTPException(status_code=403, detail="Ünite tekrarı henüz kilitli.")
        level = lesson_path.units[req.node_id]["_level"]
    else:
        if not any(v.get("stars", 0) >= 1 for k, v in progress.items() if k in lesson_path.topics):
            raise HTTPException(status_code=403, detail="Tekrar için önce bir ders bitir.")
        suffix = req.node_id[7:].upper()
        level = suffix if suffix in PATH_LEVELS else None
    correct = min(req.correct, req.total)
    pct = round(correct * 100 / req.total)
    result = record_lesson_result(uid, req.node_id, level, correct, req.total, lesson_path.xp_for(kind, pct))
    after = get_lesson_progress(uid)
    next_topic = None
    if kind == "topic" and result["best_stars"]:
        order = lesson_path.topic_order[level]
        i = order.index(req.node_id)
        if i + 1 < len(order):
            next_topic = order[i + 1]
    return {"status": "ok", **result, "next_topic": next_topic,
            "xp_total": sum(int(p.get("xp_total") or 0) for p in after.values())}


@app.get("/api/dashboard/overview")
def get_dashboard_overview(request: Request, level: Optional[str] = None):
    """Panel: özet kutucukları, bölüm/kur ilerlemesi, kategoriye göre hatalar ve günün planı.

    Havuz: seçili üniversitenin soruları (erişim varsa), yoksa genel havuzun özgün (q-orj) soruları.
    İlerleme = havuzdaki sorulardan en son doğru cevaplananların sayısı."""
    uid = _current_user_id(request)
    profile = get_profile(uid)
    token_user = get_current_user_from_request(request)
    uni_id = profile.get("university_id") or "itu"
    lvl = (level or profile.get("current_level") or "B2").upper()
    if lvl not in DASHBOARD_LEVELS:
        lvl = "B2"
    has_uni = uni_id != "general" and _has_access(token_user, uni_id)
    if has_uni:
        pool_all = [q for q in questions_data if q.get("university_id") == uni_id]
        pool_kind = "school"
    else:
        pool_all = [q for q in questions_data if q.get("university_id") == "general" and q["id"].startswith("q-orj-")]
        pool_kind = "general"

    progress = get_question_progress(uid)

    def tally(qs):
        return {
            "total": len(qs),
            "answered": sum(1 for q in qs if q["id"] in progress),
            "correct": sum(1 for q in qs if progress.get(q["id"], {}).get("last_correct")),
        }

    pool_level = [q for q in pool_all if q.get("level", "").upper() == lvl]
    by_cat = {}
    for q in pool_level:
        by_cat.setdefault(q.get("category", "General"), []).append(q)
    sections = sorted(({"category": c, **tally(qs)} for c, qs in by_cat.items()), key=lambda x: (-x["total"], x["category"]))
    levels = [{"level": L, **tally([q for q in pool_all if q.get("level", "").upper() == L])} for L in DASHBOARD_LEVELS]

    mistakes = get_mistakes(uid, is_resolved=False)
    mistakes_by_cat = {}
    for m in mistakes:
        cat = m.get("category") or "General"
        mistakes_by_cat[cat] = mistakes_by_cat.get(cat, 0) + 1

    history = get_exam_history(uid, limit=50)
    total_exams = len(history)
    avg_score = round(sum(h["score"] for h in history) / total_exams, 1) if total_exams else 0
    vocab_progress = get_vocab_progress(uid)
    daily = _build_daily(uid, lvl, sections, by_cat, progress, levels, len(mistakes))
    plan = daily.get("tasks", [])

    return {
        "university_id": uni_id,
        "level": lvl,
        "pool": pool_kind,
        "kpis": {
            "streak_days": profile.get("streak_days") or 0,
            "exams_taken": total_exams,
            "average_score": avg_score,
            "mastered_vocab": sum(1 for v in vocab_progress.values() if v == "mastered"),
            "total_vocab": len(vocabulary_data),
            "unresolved_mistakes": len(mistakes),
        },
        "sections": sections,
        "levels": levels,
        "mistakes_by_category": dict(sorted(mistakes_by_cat.items(), key=lambda kv: -kv[1])),
        "plan": plan,
        "daily": daily,
        "recent_exams": history[:5],
    }


@app.get("/api/speaking")
def get_speaking_tasks(
    request: Request,
    university_id: Optional[str] = None,
    level: Optional[str] = None,
    strict_uni: bool = False,
):
    results = speaking_data
    if university_id and university_id != "all":
        if strict_uni or university_id == "general":
            results = [t for t in results if t.get("university_id") == university_id]
        else:
            uni_only = [t for t in results if t.get("university_id") == university_id]
            gen_only = [t for t in results if t.get("university_id") == "general"]
            results = uni_only + gen_only
    if level and level != "all":
        lvl_upper = level.upper()
        lvl_matches = [t for t in results if t.get("level", "").upper() == lvl_upper]
        if lvl_matches:
            results = lvl_matches
        elif lvl_upper == "A1":
            a2_matches = [t for t in results if t.get("level", "").upper() == "A2"]
            if a2_matches:
                results = a2_matches
    # Model cevap metni görev listesinde gönderilmez; öğrenci onu konuşmasını
    # gönderdikten sonra /api/speaking/evaluate yanıtında görür.
    return [_public_prompt(t) for t in _filter_accessible(get_current_user_from_request(request), results)]

@app.get("/api/speaking/{task_id}")
def get_speaking_task(task_id: str, request: Request):
    task = next((t for t in speaking_data if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Speaking task not found")
    _require_item_access(request, task)
    return _public_prompt(task)

@app.post("/api/speaking/evaluate")
def evaluate_speaking(req: SpeakingEvaluateRequest, request: Request, _=Depends(rate_limit_ai_speaking)):
    uid = _current_user_id(request)
    if len(re.findall(r"\b[A-Za-z']+\b", req.transcript or "")) >= SPEAKING_MIN_WORDS_FOR_QUOTA:
        quota = _ai_quota(uid, "speaking")
    else:
        quota = get_ai_usage(uid, "speaking")
    result = _evaluate_speaking(req, request)
    result["daily_quota"] = quota
    return result


def _evaluate_speaking(req: SpeakingEvaluateRequest, request: Request) -> Dict[str, Any]:
    _record_study(request)
    text = (req.transcript or "").strip()
    words = re.findall(r"\b[A-Za-z']+\b", text)
    word_count = len(words)
    duration = max(req.duration_seconds or 60, 15)
    wpm = round((word_count / duration) * 60, 1)

    task = next((t for t in speaking_data if t["id"] == req.task_id), None)
    text_lower = text.lower()

    # 1. Fluency & Speaking Rate (max 25)
    # Target rate: 110 - 150 words per minute for academic fluency
    if 100 <= wpm <= 160:
        fluency_score = 23
    elif 80 <= wpm < 100 or 160 < wpm <= 180:
        fluency_score = 19
    elif 50 <= wpm < 80:
        fluency_score = 14
    else:
        fluency_score = max(6, min(10, int(wpm / 10)))

    # 2. Lexical Resource / Academic Vocabulary (max 25)
    academic_keywords = [
        "fundamental", "significant", "mitigate", "consequently", "furthermore",
        "paradigm", "infrastructure", "mobility", "autonomy", "subsidize",
        "intermittency", "biodiversity", "unprecedented", "catalyze", "proliferation",
        "perspective", "crucial", "sustainable", "inevitably", "comprehensive"
    ]
    detected_academic = [w for w in academic_keywords if w in text_lower]
    if task and "key_vocabulary" in task:
        for kw in task["key_vocabulary"]:
            if kw.lower() in text_lower and kw.lower() not in detected_academic:
                detected_academic.append(kw.lower())

    lexical_score = min(25, max(8, 10 + len(detected_academic) * 3))

    # 3. Grammatical Range & Structure (max 25)
    sentences = re.split(r"[.!?]+", text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 3]
    connectors = ["although", "because", "while", "furthermore", "however", "therefore", "in addition", "for instance", "as a result"]
    detected_connectors = [c for c in connectors if c in text_lower]
    grammar_score = min(25, max(8, 10 + len(detected_connectors) * 3 + (4 if len(sentences) >= 3 else 0)))

    # 4. Task Achievement & Guiding Questions (max 25)
    guiding_hits = 0
    if task and "guiding_questions" in task:
        for gq in task["guiding_questions"]:
            gq_keywords = [w.lower() for w in re.findall(r"\b[A-Za-z]{4,}\b", gq)]
            hits = sum(1 for kw in gq_keywords if kw in text_lower)
            if hits >= 2:
                guiding_hits += 1
    task_score = min(25, max(8, 12 + guiding_hits * 4 + (5 if word_count >= 80 else 0)))

    overall = fluency_score + lexical_score + grammar_score + task_score

    if overall >= 85:
        cefr = "C1 (Advanced Fluency)"
    elif overall >= 70:
        cefr = "B2 (Vantage - Muafiyet Yeterli)"
    elif overall >= 55:
        cefr = "B1 (Independent)"
    else:
        cefr = "A2 (Developing)"

    strengths = []
    improvements = []

    if fluency_score >= 20:
        strengths.append(f"Akıcı konuşma temposu ({wpm} kelime/dk) sınav standartlarına çok uygun.")
    else:
        improvements.append(f"Konuşma temponuz {wpm} kelime/dk. Hazırlık sınavlarında ideal tempo 110-150 kelime/dk aralığıdır.")

    if len(detected_academic) >= 3:
        strengths.append(f"Akademik kelime kullanımı zengin ({', '.join(detected_academic[:4])}).")
    else:
        improvements.append("Konuşmanızda daha fazla akademik bağlaç ve konu ile ilgili terim (AWL) kullanmaya özen gösterin.")

    if len(detected_connectors) >= 2:
        strengths.append("Fikir geçişleri bağlaçlarla desteklenmiş.")
    else:
        improvements.append("Cümlelerinizi 'Furthermore', 'Consequently', 'On the other hand' gibi bağlaçlarla bağlayın.")

    return {
        "word_count": word_count,
        "speaking_rate_wpm": wpm,
        "overall_score": overall,
        "cefr_level": cefr,
        "is_passing": overall >= 65,
        "scores": {
            "fluency_and_coherence": fluency_score,
            "lexical_resource": lexical_score,
            "grammatical_range": grammar_score,
            "task_achievement": task_score
        },
        "detected_academic_words": detected_academic,
        "detected_transitions": detected_connectors,
        "strengths_tr": strengths,
        "improvements_tr": improvements,
        "model_transcript": task.get("model_answer_transcript") if task else ""
    }


# ---------------- Konuşma alıştırması: konuşan yapay zeka ----------------
# EVREN metin tabanlı, ses işlemiyor. Döngü: öğrenci konuşur -> İSTEMCİ sesi metne çevirir
# (tarayıcıda SpeechRecognition, mobilde speech_to_text) -> sunucu -> EVREN -> istemci metni
# seslendirir. SES KAYDI SUNUCUYA HİÇ GELMİYOR ve saklanmıyor; yalnızca metin dökümü.
#
# HIZ: turlarda EVREN `dusunme=False` ile çağrılıyor. 02.12.2026 ölçümü: düşünme açıkken
# ortalama 10.3 saniye ve üç turdan biri BOŞ dönüyordu; kapalıyken 1.0 saniye ve boş yok.
# Karşılıklı konuşma ancak bu ayarla kurulabiliyor. PUANLAMA düşünme açık ve arka planda.
#
# GÜVEN: döküm sunucuda tutuluyor (speaking_sessions). Puanlama istemcinin gönderdiği metne
# değil o kayda bakıyor; yoksa öğrenci kendi dökümünü yazıp yüksek puan alabilirdi.

# Robot yanıt vermezse konuşma KOPMAMALI: öğrenci mikrofona konuşmuş ve karşılık bekliyor.
KONUSMA_YEDEK_YANITLARI = {
    "exam": "Thank you. Could you say a little more about that, with an example?",
    "chat": "I see. Could you tell me a bit more about that?",
}


class SpeakingChatStartRequest(BaseModel):
    # 'exam' = sınav provası (gerçek görev verilir), 'chat' = serbest sohbet
    mode: str = Field("chat", max_length=8)
    task_id: Optional[str] = Field(None, max_length=60)
    level: str = Field("B2", max_length=2)
    university_id: Optional[str] = Field(None, max_length=50)

    @field_validator("mode")
    @classmethod
    def kip_gecerli(cls, v):
        v = (v or "chat").strip().lower()
        if v not in konusma.KIPLER:
            raise ValueError("Kip 'exam' ya da 'chat' olmalı.")
        return v

    @field_validator("level")
    @classmethod
    def seviye_gecerli(cls, v):
        v = (v or "B2").strip().upper()
        if v not in ("A1", "A2", "B1", "B2", "C1", "C2"):
            raise ValueError("Seviye A1-C2 arasında olmalı.")
        return v


class SpeakingChatTurnRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=64, pattern=r"^[a-f0-9]+$")
    # Öğrencinin söylediği, istemcide metne çevrilmiş hali.
    text: str = Field(..., min_length=1, max_length=konusma.AZAMI_TUR_KARAKTER)

    @field_validator("text", mode="before")
    @classmethod
    def temizle(cls, v):
        return sanitize_text(v, strip_tags=True)


def _konusma_gorevi(task_id: Optional[str]) -> Optional[Dict[str, Any]]:
    if not task_id:
        return None
    return next((t for t in speaking_data if t["id"] == task_id), None)


def _konusma_ogrenci_dokumu(turlar: List[Dict[str, Any]]) -> str:
    return " ".join((t.get("metin") or "") for t in turlar if t.get("rol") == "ogrenci").strip()


def _konusma_yaniti(kayit: Dict[str, Any], uid: int) -> Dict[str, Any]:
    """Durum sorgusunun ve bitirmenin ortak yanıtı."""
    ogrenci_turu = sum(1 for t in kayit["turns"] if t.get("rol") == "ogrenci")
    out = {
        "session_id": kayit["id"],
        "mode": kayit["mode"],
        "task_id": kayit["task_id"],
        "level": kayit["level"],
        "status": kayit["status"],
        "scorer": kayit["scorer"],
        "turns": kayit["turns"],
        "turn_count": ogrenci_turu,
        "max_turns": konusma.AZAMI_TUR,
        "scoring_pending": kayit["status"] == "scoring",
        "result": kayit["result"] or {},
        # daily_quota HER ZAMAN veritabanından tazelenir; kayda gömülse öğrenci saatler
        # önceki "kalan hak" sayısını görürdü (yazma tarafında aynı karar).
        "daily_quota": get_ai_usage(uid, "speaking"),
    }
    return out


def _konusma_isci(session_id: str, uid: int, turlar: List[Dict[str, Any]], kip: str,
                  seviye: str, universite: str, kural_sonuc: Dict[str, Any]) -> None:
    """Konuşmanın tamamını EVREN'e puanlatır. İstisna FIRLATMAZ: arka planda fırlatılan
    istisna @app.exception_handler(Exception) yolundan geçmez, yani hiçbir yere kaydedilmez."""
    try:
        sonuc = konusma.puanla(turlar, kip=kip, seviye=seviye, universite=universite)
        if sonuc:
            birlesik = dict(kural_sonuc)
            # EVREN yalnızca dört ölçüt puanını, CEFR'i, barajı ve Türkçe geri bildirimi ezer.
            # ÖLÇÜLEBİLİR alanlar (sözcük sayısı, konuşma hızı) kural tabanlıdan kalır.
            birlesik.update(sonuc)
            if finish_speaking_session(session_id, birlesik, "evren"):
                return
            return  # satır bu arada kapanmış (bayatlık ya da açılış süpürmesi)
        fail_speaking_session(session_id, "EVREN sonuc dondurmedi",
                              result=kural_sonuc, scorer="rules")
    except Exception as exc:
        try:
            mesaj = f"Konuşma puanlaması başarısız: {type(exc).__name__}: {exc}"
            _mon_log.error("Konuşma işçisi düştü: %s", _scrub(mesaj, 500))
            event = record_error("server", mesaj, "".join(_traceback.format_exception(
                type(exc), exc, exc.__traceback__)), location="konusma_isci", user_id=uid,
                version=app_version())
            send_error_alert(event, "server", mesaj, "konusma_isci", _alert_admin)
        except Exception:
            _mon_log.exception("Konuşma işçisinin hatası kaydedilemedi")
        try:
            fail_speaking_session(session_id, type(exc).__name__,
                                  result=kural_sonuc, scorer="rules")
        except Exception:
            _mon_log.exception("Konuşma oturumu 'failed' işaretlenemedi")
    finally:
        _evren_yer_birak()


@app.post("/api/speaking/chat/start")
def speaking_chat_start(req: SpeakingChatStartRequest, request: Request,
                        _=Depends(rate_limit_speaking_turn)):
    """Konuşmayı başlatır ve robotun İLK sözünü döner."""
    uid = _current_user_id(request)
    gorev = _konusma_gorevi(req.task_id)
    if req.mode == "exam" and req.task_id and not gorev:
        raise HTTPException(status_code=404, detail="Konuşma görevi bulunamadı.")
    # Sınav provasında ücretli üniversite içeriği erişim istiyor; serbest sohbet herkese açık.
    # _require_item_access bir ÖĞE sözlüğü bekliyor (university_id alanına bakıyor).
    uni = (gorev or {}).get("university_id") or (req.university_id or "general")
    if req.mode == "exam":
        _require_item_access(request, {"university_id": uni})

    seviye = (gorev or {}).get("level") or req.level
    session_id = _uuid.uuid4().hex
    turlar: List[Dict[str, Any]] = []

    robot = konusma.robot_yaniti(req.mode, turlar, gorev=gorev, seviye=seviye,
                                 universite=(gorev or {}).get("target_university", ""))
    if not robot:
        robot = ("Hello. Let's begin: please introduce yourself in a few sentences."
                 if req.mode == "exam" else
                 "Hi! Nice to meet you. What did you do today?")
    turlar.append({"rol": "robot", "metin": robot})

    create_speaking_session(session_id, uid, mode=req.mode, task_id=req.task_id or "",
                            university_id=uni, level=seviye, turns=turlar)
    prune_speaking_sessions(uid)
    _record_study(request)

    return {
        "session_id": session_id,
        "mode": req.mode,
        "level": seviye,
        "robot_text": robot,
        "turn_count": 0,
        "max_turns": konusma.AZAMI_TUR,
        "evren_connected": evren.yapilandirildi(),
        "task": {
            "id": gorev["id"], "title": gorev.get("title", ""),
            "instructions_tr": gorev.get("instructions_tr", ""),
            "prep_time_seconds": gorev.get("prep_time_seconds", 60),
            "speak_time_seconds": gorev.get("speak_time_seconds", 120),
        } if gorev else None,
    }


@app.post("/api/speaking/chat/turn")
def speaking_chat_turn(req: SpeakingChatTurnRequest, request: Request,
                       _=Depends(rate_limit_speaking_turn)):
    """Öğrencinin söylediğini kaydeder ve robotun karşılığını döner (ölçülen süre ~1 saniye)."""
    uid = _current_user_id(request)
    kayit = get_speaking_session(req.session_id, uid)
    if not kayit:
        raise HTTPException(status_code=404, detail="Konuşma oturumu bulunamadı.")
    if kayit["status"] != "active":
        raise HTTPException(status_code=409, detail="Bu konuşma kapandı.")

    ogrenci_turu = sum(1 for t in kayit["turns"] if t.get("rol") == "ogrenci")
    if ogrenci_turu >= konusma.AZAMI_TUR:
        raise HTTPException(
            status_code=409,
            detail=f"Bir konuşmada en fazla {konusma.AZAMI_TUR} tur konuşulabilir. "
                   "Konuşmayı bitirip puanını alabilirsin.")

    turlar = append_speaking_turns(req.session_id, uid, [{"rol": "ogrenci", "metin": req.text}])
    if turlar is None:
        raise HTTPException(status_code=409, detail="Bu konuşma kapandı.")

    gorev = _konusma_gorevi(kayit["task_id"])
    robot = konusma.robot_yaniti(kayit["mode"], turlar, gorev=gorev, seviye=kayit["level"],
                                 universite=(gorev or {}).get("target_university", ""))
    yedek = not robot
    if yedek:
        # EVREN'e ulaşılamadı. Öğrenci mikrofona konuştu ve karşılık bekliyor; sabit bir
        # cümleyle konuşmayı sürdürüyoruz, hata ekranı göstermiyoruz.
        robot = KONUSMA_YEDEK_YANITLARI.get(kayit["mode"], KONUSMA_YEDEK_YANITLARI["chat"])
    turlar = append_speaking_turns(req.session_id, uid, [{"rol": "robot", "metin": robot}]) or turlar
    _record_study(request)

    ogrenci_turu = sum(1 for t in turlar if t.get("rol") == "ogrenci")
    sozcuk = konusma.sozcuk_sayisi(_konusma_ogrenci_dokumu(turlar))
    return {
        "robot_text": robot,
        "fallback": yedek,
        "turn_count": ogrenci_turu,
        "max_turns": konusma.AZAMI_TUR,
        "word_count": sozcuk,
        # Puanlama için yeterli söz söylendi mi: altındaysa günlük hak harcanmaz.
        "can_score": sozcuk >= konusma.PUAN_ICIN_EN_AZ_SOZCUK,
        "limit_reached": ogrenci_turu >= konusma.AZAMI_TUR,
    }


@app.post("/api/speaking/chat/{session_id}/finish")
def speaking_chat_finish(session_id: str, request: Request,
                         _=Depends(rate_limit_ai_speaking)):
    """Konuşmayı kapatır, kural tabanlı puanı HEMEN döner ve EVREN puanlamasını arka plana atar."""
    uid = _current_user_id(request)
    if not re.fullmatch(r"[a-f0-9]{8,64}", session_id or ""):
        raise HTTPException(status_code=404, detail="Konuşma oturumu bulunamadı.")
    kayit = get_speaking_session(session_id, uid)
    if not kayit:
        raise HTTPException(status_code=404, detail="Konuşma oturumu bulunamadı.")
    if kayit["status"] != "active":
        # Zaten kapanmış: puanı (ya da bekleyen durumu) olduğu gibi döndür, hak harcamadan.
        return _konusma_yaniti(kayit, uid)

    dokum = _konusma_ogrenci_dokumu(kayit["turns"])
    sozcuk = konusma.sozcuk_sayisi(dokum)
    if sozcuk < konusma.PUAN_ICIN_EN_AZ_SOZCUK:
        raise HTTPException(
            status_code=422,
            detail=f"Puanlama için en az {konusma.PUAN_ICIN_EN_AZ_SOZCUK} kelime konuşman "
                   f"gerekiyor (şu an {sozcuk}). Biraz daha konuşup tekrar dene.")

    if not start_speaking_scoring(session_id, uid):
        # Yarış: aynı oturum iki kez bitirilmek istendi. İkincisi hak harcamaz.
        tekrar = get_speaking_session(session_id, uid)
        return _konusma_yaniti(tekrar or kayit, uid)

    # Hak, puanlama GERÇEKTEN başladığı anda harcanır (yazma tarafıyla aynı: her istekte bir
    # kez, iade yok). start_speaking_scoring yarışı çözdüğü için iki kez harcanamaz.
    quota = _ai_quota(uid, "speaking")

    # Kural tabanlı puan: EVREN'e ulaşılamazsa öğrencinin elinde kalan puan bu.
    sahte = SpeakingEvaluateRequest(
        transcript=dokum[:10000], task_id=kayit["task_id"] or "spk_boun_01",
        duration_seconds=max(15, min(3600, sozcuk * 60 // 130 or 60)))
    kural_sonuc = _evaluate_speaking(sahte, request)
    kural_sonuc["word_count"] = sozcuk

    gorev = _konusma_gorevi(kayit["task_id"])
    universite = (gorev or {}).get("target_university", "")
    basladi = (evren.yapilandirildi() and not _evren_gunluk_tavan_asildi()
               and _evren_yer_ayir())
    if basladi:
        try:
            # EVREN_ARKA_PLAN yazma tarafıyla AYNI dikiş: testlerde iş isteğin içinde sırayla
            # koşar, böylece hiçbir test zamanlamaya bağlı olmaz.
            args = (session_id, uid, kayit["turns"], kayit["mode"], kayit["level"],
                    universite, kural_sonuc)
            if EVREN_ARKA_PLAN:
                threading.Thread(target=_konusma_isci, name="prepmaster-konusma",
                                 daemon=True, args=args).start()
            else:
                _konusma_isci(*args)
        except Exception:
            _evren_yer_birak()
            fail_speaking_session(session_id, "is baslatilamadi",
                                  result=kural_sonuc, scorer="rules")
            _mon_log.exception("Konuşma puanlama iş parçacığı başlatılamadı")
    else:
        # EVREN yok ya da sıra dolu: kural tabanlı puan geçerli, oturum hemen kapanır.
        finish_speaking_session(session_id, kural_sonuc, "rules")

    guncel = get_speaking_session(session_id, uid) or kayit
    yanit = _konusma_yaniti(guncel, uid)
    yanit["daily_quota"] = quota
    return yanit


@app.get("/api/speaking/chat/{session_id}")
def speaking_chat_status(session_id: str, request: Request,
                         _=Depends(rate_limit_ai_writing_status)):
    """Konuşmanın durumu ve hazırsa puanı. Sahiplik SQL'in WHERE'inde."""
    uid = _current_user_id(request)
    if not re.fullmatch(r"[a-f0-9]{8,64}", session_id or ""):
        raise HTTPException(status_code=404, detail="Konuşma oturumu bulunamadı.")
    kayit = get_speaking_session(session_id, uid)
    if not kayit:
        raise HTTPException(status_code=404, detail="Konuşma oturumu bulunamadı.")
    # Bayat 'scoring': süreç çökerse açılış süpürmesi çalışmaz, okuma anında ikinci savunma.
    if kayit["status"] == "scoring" and _degerlendirme_bayat_mi(
            {"started_at": kayit["updated_at"], "created_at": kayit["created_at"]}):
        fail_speaking_session(session_id, "zaman asimi")
        kayit = get_speaking_session(session_id, uid) or kayit
    return _konusma_yaniti(kayit, uid)

# --- Cloud Sync Endpoints (Web-Mobile Two-Way Sync) ---
@app.get("/api/sync/pull")
def sync_pull(request: Request):
    """Öğrencinin sunucudaki güncel hali; web ve mobil aynı veriyi buradan alır."""
    uid = _current_user_id(request)
    profile = get_profile(uid)
    mistakes = get_mistakes(uid)
    vocab_progress = get_vocab_progress(uid)
    exam_history = get_exam_history(uid, limit=100)
    
    return {
        "profile": profile,
        "mistakes": mistakes,
        "vocab_progress": vocab_progress,
        "exam_history": exam_history,
        "server_timestamp": datetime.utcnow().isoformat()
    }

@app.post("/api/sync/push")
def sync_push(req: SyncPushRequest, request: Request):
    """
    Mobilin çevrimdışı giden kutusunu uygular. Sıra önemli: önce yeni yanlışlar,
    sonra çözülenler (aynı soru çevrimdışıyken önce yanlış sonra doğru yapıldıysa çözülmüş kalır).
    """
    uid = _current_user_id(request)
    updates = {"profile_updated": False, "mistakes_synced": 0, "mistakes_resolved": 0,
               "vocab_synced": 0, "exams_saved": 0}

    if req.profile:
        current = get_profile(uid)
        uni = str(req.profile.get("university_id") or current.get("university_id") or "itu")
        if not any(u["id"] == uni for u in universities_data):
            uni = current.get("university_id") or "itu"
        level = str(req.profile.get("current_level") or current.get("current_level") or "B2").upper()
        if level not in ("A1", "A2", "B1", "B2", "C1", "C2"):
            level = current.get("current_level") or "B2"
        try:
            target = int(req.profile.get("target_score") or current.get("target_score") or 65)
        except (TypeError, ValueError):
            target = 65
        update_profile(uid, uni, level, max(0, min(100, target)))
        updates["profile_updated"] = True

    # Telefonda çevrimdışı çalışıldıysa bugün seriye işlensin
    if req.mistakes or req.resolved_mistakes or req.vocab_progress or req.exam_attempts or req.listening_attempts:
        record_study_day(uid)

    if req.mistakes:
        updates["mistakes_synced"] = bulk_upsert_mistakes(uid, req.mistakes)

    if req.resolved_mistakes:
        updates["mistakes_resolved"] = bulk_resolve_mistakes(uid, req.resolved_mistakes)

    if req.vocab_progress:
        updates["vocab_synced"] = bulk_upsert_vocab_progress(uid, req.vocab_progress)

    if req.exam_attempts:
        q_map = None
        for ea in req.exam_attempts:
            if not isinstance(ea, dict):
                continue
            if ea.get("pending"):
                # Mobil 2.4.0+: telefon anahtarı bilmediği için puan HESAPLAMADI.
                # Puan ve Hata Kasası burada, sunucudaki anahtarla üretilir; istemcinin
                # gönderdiği skor alanları (varsa) yok sayılır.
                if q_map is None:
                    q_map = _all_question_map()
                if _puanla_bekleyen_sinav(uid, ea, q_map):
                    updates["exams_saved"] += 1
                continue
            save_exam_attempt(
                user_id=uid,
                university_id=str(ea.get("university_id", "itu"))[:50],
                level=str(ea.get("level", "B2"))[:10],
                score=max(0.0, min(100.0, float(ea.get("score") or 0))),
                total_questions=max(0, int(ea.get("total_questions") or 0)),
                correct_count=max(0, int(ea.get("correct_count") or 0)),
                duration_seconds=max(0, int(ea.get("duration_seconds") or 0)),
                answers=ea.get("answers") if isinstance(ea.get("answers"), dict) else {},
                created_at=str(ea["created_at"])[:19].replace("T", " ") if ea.get("created_at") else None,
            )
            updates["exams_saved"] += 1

    if req.listening_attempts:
        kullanici = None
        for la in req.listening_attempts:
            if not isinstance(la, dict):
                continue
            track = next((t for t in listening_data if t.get("id") == str(la.get("track_id") or "")), None)
            if not track or not track.get("questions"):
                continue
            if kullanici is None:
                kullanici = get_current_user_from_request(request)
            if not _has_access(kullanici, track.get("university_id") or "general"):
                continue
            cevaplar = _temiz_cevaplar(la.get("answers"))
            if not cevaplar:
                continue
            _puanla_dinleme(uid, track, cevaplar, _sinirli_int(la.get("duration_seconds"), 86400),
                            created_at=_senkron_zamani(la.get("created_at")))
            updates["exams_saved"] += 1

    return {"status": "success", "synced": updates, "timestamp": datetime.utcnow().isoformat()}


def _temiz_cevaplar(raw: Any) -> Dict[str, str]:
    """Giden kutusundan gelen cevap sözlüğünü süzer (en fazla 200 soru, kısa değerler)."""
    if not isinstance(raw, dict):
        return {}
    temiz: Dict[str, str] = {}
    for k, v in list(raw.items())[:200]:
        if not isinstance(k, str) or len(k) > 100 or v is None:
            continue
        deger = str(v).strip()[:500]
        if deger:
            temiz[k] = deger
    return temiz


def _sinirli_int(raw: Any, ust: int) -> int:
    try:
        return max(0, min(ust, int(raw or 0)))
    except (TypeError, ValueError):
        return 0


def _senkron_zamani(raw: Any) -> Optional[str]:
    return str(raw)[:19].replace("T", " ") if raw else None


def _puanla_bekleyen_sinav(uid: int, ea: Dict[str, Any], q_map: Dict[str, Any]) -> bool:
    """Telefonun puanlayamadığı (anahtarı cihazda olmayan) sınavı sunucuda puanlar.

    Kural `/api/exam/submit` ile aynı: payda gösterilen sorular (boş bırakılan da
    yanlış sayılır), yanlış cevaplanan Hata Kasası'na yazılır, doğru cevaplanan
    oradan çıkar. Tanınan soru yoksa sahte bir %0 kaydı açılmaz.
    """
    cevaplar = _temiz_cevaplar(ea.get("answers"))
    ids_raw = ea.get("question_ids")
    gosterilen_ids = [str(i) for i in ids_raw[:200]] if isinstance(ids_raw, list) else []
    presented = [qid for qid in gosterilen_ids if qid in q_map]
    presented = list(dict.fromkeys(presented + [qid for qid in cevaplar if qid in q_map]))
    if not presented:
        return False

    universite = str(ea.get("university_id") or "itu")[:50]
    seviye = str(ea.get("level") or "B2")[:10]
    dogru = 0
    progress_rows = []
    for qid in presented:
        q = q_map[qid]
        secilen = cevaplar.get(qid)
        is_correct = bool(secilen) and check_answer(q, secilen)
        if secilen:
            progress_rows.append({"question_id": qid, "university_id": q.get("university_id"), "level": q.get("level"),
                                  "category": q.get("category"), "is_correct": is_correct})
        if is_correct:
            dogru += 1
            resolve_mistake(uid, qid)
        elif secilen:
            record_mistake(
                user_id=uid,
                question_id=qid,
                university_id=q.get("university_id", universite),
                level=q.get("level", seviye),
                category=q.get("category", "General"),
                wrong_answer=secilen,
            )
    if progress_rows:
        record_question_answers(uid, progress_rows)

    toplam = len(presented)
    save_exam_attempt(
        user_id=uid,
        university_id=universite,
        level=seviye,
        score=round((dogru / toplam) * 100, 1),
        total_questions=toplam,
        correct_count=dogru,
        duration_seconds=_sinirli_int(ea.get("duration_seconds"), 86400),
        answers=cevaplar,
        created_at=_senkron_zamani(ea.get("created_at")),
    )
    return True

# --- Mock Exam Mode (Full University Trial Exam) ---
@app.get("/api/exam/mock/{university_id}")
def generate_mock_exam(university_id: str, request: Request, level: Optional[str] = None):
    if not _has_access(get_current_user_from_request(request), university_id):
        raise HTTPException(
            status_code=403,
            detail={
                "error": "membership_required",
                "message": f"{university_id.upper()} hazırlık sınavları kilitlidir. Bu üniversitenin denemelerini çözmek için 50 TL üyelik gereklidir.",
                "university_id": university_id,
                "price_try": 50.0
            }
        )

    uni = next((u for u in universities_data if u["id"] == university_id), universities_data[0])
    target_level = (level or "B2").upper()

    # 1. Select questions strictly from THIS university's pool (700+ questions, 115+ per level; first 30 used)
    uni_all_questions = [q for q in questions_data if q.get("university_id") == university_id]
    uni_exact_level = [q for q in uni_all_questions if q.get("level", "").upper() == target_level]

    adjacent_order = {
        "A1": ["A2", "B1", "B2", "C1", "C2"],
        "A2": ["A1", "B1", "B2", "C1", "C2"],
        "B1": ["B2", "A2", "C1", "A1", "C2"],
        "B2": ["B1", "C1", "A2", "C2", "A1"],
        "C1": ["B2", "C2", "B1", "A2", "A1"],
        "C2": ["C1", "B2", "B1", "A2", "A1"]
    }
    uni_adj_questions = []
    for adj_lvl in adjacent_order.get(target_level, ["B1", "C1"]):
        uni_adj_questions.extend([q for q in uni_all_questions if q.get("level", "").upper() == adj_lvl])

    random.shuffle(uni_exact_level)
    random.shuffle(uni_adj_questions)
    combined_uni = uni_exact_level + uni_adj_questions

    if len(combined_uni) < 30:
        gen_supp = [q for q in questions_data if q.get("university_id") == "general" and q.get("level", "").upper() == target_level]
        random.shuffle(gen_supp)
        combined_uni.extend(gen_supp)

    final_questions = combined_uni[:30]

    # 2. Select matching listening track for THIS university and target_level
    lis_track = next((lt for lt in listening_data if lt.get("university_id") == university_id and lt.get("level", "").upper() == target_level), None)
    if not lis_track:
        lis_track = next((lt for lt in listening_data if lt.get("university_id") == university_id), None)
    if not lis_track:
        lis_track = next((lt for lt in listening_data if lt.get("level", "").upper() == target_level), listening_data[0] if listening_data else None)

    # 3. Select matching essay prompt for target_level
    essay_guide = next((wg for wg in writing_guides_data if wg.get("level", "").upper() == target_level), None)
    if not essay_guide and target_level == "A1":
        essay_guide = next((wg for wg in writing_guides_data if wg.get("level", "").upper() == "A2"), None)
    if not essay_guide:
        essay_guide = writing_guides_data[0] if writing_guides_data else None

    # 4. Select matching speaking prompt for THIS university and target_level
    spk_task = next((st for st in speaking_data if st.get("university_id") == university_id and st.get("level", "").upper() == target_level), None)
    if not spk_task:
        spk_task = next((st for st in speaking_data if st.get("university_id") == university_id), None)
    if not spk_task:
        spk_task = next((st for st in speaking_data if st.get("level", "").upper() == target_level), speaking_data[0] if speaking_data else None)

    return {
        "university": uni,
        "level": target_level,
        "exam_title": f"{uni.get('name')} ({uni.get('exam_name')}) • {target_level} Deneme Sınavı",
        "duration_minutes": uni.get("duration_minutes", 120),
        "passing_score": uni.get("passing_score", 60),
        # Deneme paketi yalnızca soruyu taşır; puanlama /api/exam/submit'te sunucuda yapılır
        # ve doğru cevaplar sınav bitince o yanıtta döner.
        "sections": {
            "multiple_choice": [_public_question(q) for q in final_questions],
            "listening": _public_listening_track(lis_track, keep_audio_script=False),
            "writing_prompt": _public_prompt(essay_guide),
            "speaking_prompt": _public_prompt(spk_task)
        }
    }

# ---------------------------------------------------------------- Tam deneme sınavı
# Eski /api/exam/mock bölüm yapısını yok sayıyordu (düz 30 soru, dinleme/yazma/konuşma
# yanıtta gelip arayüzde çöpe gidiyordu, puan ağırlıksızdı). Burası üniversitenin kendi
# bölümlerini, sürelerini ve ağırlıklarını kullanır. Eski uç mobil 2.3.x için DURUYOR.

class FullExamStartRequest(BaseModel):
    university_id: str = Field(..., min_length=1, max_length=50)
    level: Optional[str] = Field(None, max_length=2)


class FullExamSubmitRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=64)
    answers: Dict[str, Any] = Field(default_factory=dict)
    # Yazma/konuşma bölümlerinin puanı: {bölüm adı: 0-100}. Öğrencinin metni ayrı uçlardan
    # (writing/speaking evaluate) değerlendirilir, sonucu buraya gelir. Verilmeyen bölüm
    # puanlanmamış sayılır ve ağırlığı toplamdan DÜŞÜLÜR.
    open_scores: Dict[str, float] = Field(default_factory=dict)
    # Yazma bölümünün puanı artık istemciden GELMEZ: istemci yalnızca değerlendirmenin kimliğini
    # gönderir, sunucu puanı kendi kaydından okur. Böylece yazma puanının kaynağı istemcinin
    # gönderdiği bir sayı olmaktan çıkıyor ve arka plandaki EVREN sonucu da sınava girebiliyor.
    writing_evaluation_id: Optional[str] = Field(default=None, min_length=8, max_length=64,
                                                 pattern=r"^[a-f0-9]+$")

    @field_validator("answers")
    @classmethod
    def cevap_siniri(cls, v):
        if len(v) > 300:
            raise ValueError("Çok fazla cevap gönderildi.")
        return v

    @field_validator("open_scores")
    @classmethod
    def acik_puan_araligi(cls, v):
        for ad, p in (v or {}).items():
            if not (0 <= float(p) <= 100):
                raise ValueError(f"{ad}: puan 0-100 arasında olmalı.")
        return v


def _public_full_exam(exam: Dict[str, Any]) -> Dict[str, Any]:
    """Cevap anahtarı AYIKLANMIŞ kopya. Sunucudaki asıl kopya oturumda durur."""
    bolumler = []
    for b in exam.get("sections", []):
        bolumler.append({
            **{k: b[k] for k in ("name", "kind", "secondary_kind", "weight_percent",
                                 "duration_minutes", "description")},
            "questions": [_public_question(q) for q in b.get("questions") or []],
            "tracks": [_public_listening_track(t, keep_audio_script=False) for t in b.get("tracks") or []],
            "tasks": [_public_reading_task(t) for t in b.get("tasks") or []],
            "prompts": [{**_public_prompt(p), "prompt_kind": p.get("prompt_kind")} for p in b.get("prompts") or []],
        })
    return {**{k: exam[k] for k in ("university_id", "level", "exam_title",
                                    "duration_minutes", "passing_score")},
            "sections": bolumler}


@app.post("/api/exam/full/start")
def full_exam_start(req: FullExamStartRequest, request: Request):
    uid = _current_user_id(request)
    uni = next((u for u in universities_data if u["id"] == req.university_id), None)
    if not uni:
        raise HTTPException(status_code=404, detail="Üniversite bulunamadı.")
    _require_item_access(request, {"university_id": uni["id"]})

    exam = full_exam.build_exam(
        uni, req.level or _path_start_level(uid),
        questions=questions_data, listening=listening_data, reading_tasks=reading_tasks_data,
        writing=writing_guides_data, speaking=speaking_data)
    if not exam["sections"]:
        raise HTTPException(status_code=409,
                            detail="Bu üniversitenin bölümleri henüz deneme sınavına hazır değil.")

    session_id = _uuid.uuid4().hex
    create_exam_session(session_id, uid, uni["id"], exam["level"], exam)
    prune_exam_sessions(uid)
    _record_study(request)
    return {"session_id": session_id, **_public_full_exam(exam)}


@app.post("/api/exam/full/submit")
def full_exam_submit(req: FullExamSubmitRequest, request: Request):
    uid = _current_user_id(request)
    oturum = get_exam_session(req.session_id, uid)
    if not oturum:
        raise HTTPException(status_code=404, detail="Sınav oturumu bulunamadı.")
    if not finish_exam_session(req.session_id, uid):
        raise HTTPException(status_code=409, detail="Bu sınav zaten tamamlandı.")

    exam = oturum["exam"]
    # Açık puan yalnızca gerçekten açık (otomatik puanlanamayan) bölümler için kabul edilir;
    # yoksa istemci çoktan seçmeli bölüme de 100 yazdırabilirdi.
    acik_adlar = {b["name"] for b in exam["sections"]
                  if b["kind"] in full_exam.OPEN_KINDS and not full_exam.section_items(b)}
    # Yazma bölümünün puanı İSTEMCİDEN HİÇ KABUL EDİLMEZ. Eskiden istemci bu bölüm için bir sayı
    # gönderiyordu ve o sayı karneye kalıcı yazılıyordu; hiç kompozisyon yazmayan biri bölümün
    # bütün ağırlığını alabilirdi. Artık istemci yalnızca değerlendirmenin kimliğini gönderir,
    # puanı sunucu kendi kaydından okur. (Konuşma bölümü hâlâ istemciden geliyor: oraya henüz
    # sunucu tarafı bir değerlendirme bağlanmadı.)
    yazma_adlari = [b["name"] for b in exam["sections"]
                    if b["kind"] == "writing" and b["name"] in acik_adlar]
    acik = {k: v for k, v in (req.open_scores or {}).items()
            if k in acik_adlar and k not in yazma_adlari}

    # Değerlendirme hâlâ 'pending' ise satırdaki kural tabanlı puan kullanılır: EVREN'i beklemek
    # sınavı süresiz askıya alamaz. Kayıt TEK KULLANIMLIK okunur, yoksa aynı yüksek puanlı
    # değerlendirme her sınav denemesinde yeniden gönderilebilirdi.
    # try/except ŞART: bu okuma finish_exam_session'dan SONRA geliyor, yani oturum çoktan
    # tüketilmiş durumda. Burada fırlatılan bir veritabanı hatası 500 döndürür ve öğrenci
    # aynı sınavı tekrar gönderemez (409) — bütün cevapları kaybeder. Yazma puanını kaybetmek
    # sınavı kaybetmekten iyidir.
    yazma_kaynagi = ""
    if req.writing_evaluation_id and yazma_adlari:
        try:
            kayit = consume_writing_evaluation(req.writing_evaluation_id, uid)
            if kayit:
                puan = kayit["result"].get("overall_score")
                if isinstance(puan, (int, float)) and 0 <= float(puan) <= 100:
                    acik[yazma_adlari[0]] = float(puan)
                    yazma_kaynagi = kayit["scorer"] if kayit["status"] == "done" else "rules"
        except Exception:
            _mon_log.exception("Yazma değerlendirmesi sınav puanına eklenemedi")

    sonuc = full_exam.score_exam(exam, req.answers or {}, open_scores=acik, check=check_answer)

    # Yanlışlar Hata Kasası'na; boş bırakılanlar GİRMEZ (bilgi eksikliği değil zaman olabilir).
    for b in exam["sections"]:
        for q in full_exam.section_items(b):
            verilen = (req.answers or {}).get(q.get("id"))
            if verilen is None or verilen == "":
                continue
            if check_answer(q, verilen):
                resolve_mistake(uid, q["id"])
            else:
                record_mistake(user_id=uid, question_id=q["id"],
                               university_id=q.get("university_id", "general"),
                               level=q.get("level", exam["level"]),
                               category=q.get("category", "Deneme"),
                               wrong_answer=str(verilen)[:200])

    save_exam_attempt(uid, exam["university_id"], exam["level"], sonuc["score"],
                      total_questions=sum(s["total"] for s in sonuc["sections"]),
                      correct_count=sum(s["correct"] for s in sonuc["sections"]),
                      duration_seconds=int(exam.get("duration_minutes") or 0) * 60,
                      answers=req.answers or {})
    # writing_scorer: yazma puanı kimden geldi ("evren" / "rules"), boşsa yazma puanlanmadı.
    # Sonuç ekranı bunu yazıyor ki öğrenci iki puanlayıcıyı karıştırmasın.
    return {"status": "ok", "exam_title": exam["exam_title"], "writing_scorer": yazma_kaynagi, **sonuc}


# --- Student Summary Report Card (PDF/Print View) ---
@app.get("/api/report/summary")
def get_student_report_summary(request: Request):
    uid = _current_user_id(request)
    profile = get_profile(uid)
    history = get_exam_history(uid, limit=50)
    mistakes = get_mistakes(uid, is_resolved=False)
    vocab_progress = get_vocab_progress(uid)
    
    total_exams = len(history)
    avg_score = round(sum(h["score"] for h in history) / total_exams, 1) if total_exams > 0 else 0
    mastered_count = sum(1 for s in vocab_progress.values() if s == "mastered")
    
    # Group mistakes by category
    category_counts = {}
    for m in mistakes:
        cat = m.get("category", "General")
        category_counts[cat] = category_counts.get(cat, 0) + 1
        
    uni = next((u for u in universities_data if u["id"] == profile.get("university_id")), universities_data[0])
    passing_score = uni.get("passing_score", 60)
    is_ready = avg_score >= passing_score and len(mistakes) <= 5
    
    return {
        "student_profile": profile,
        "target_university": uni,
        "readiness_status": "Muafiyete Hazır (Geçer Not)" if is_ready else "Geliştirilmeli (Eksik Konular Var)",
        "readiness_color": "emerald" if is_ready else "amber",
        "average_score": avg_score,
        "passing_score": passing_score,
        "total_exams_taken": total_exams,
        "unresolved_mistakes_count": len(mistakes),
        "mistakes_by_category": category_counts,
        "mastered_vocabulary_count": mastered_count,
        "total_vocabulary_count": len(vocabulary_data),
        "mistake_details": mistakes[:15],
        "generated_at": datetime.utcnow().strftime("%d.%m.%Y %H:%M")
    }


# --- PayTR ödeme sonucu sayfası (PayTR penceresi buraya yönlendirir) ---
@app.get("/odeme-sonuc")
def payment_result_page():
    return FileResponse(STATIC_DIR / "odeme-sonuc.html", media_type="text/html")


# --- Mobil Uygulama (Android APK) İndirme & Bilgi Uç Noktaları ---
def _resolve_apk_path() -> Optional[Path]:
    candidates = [
        STATIC_DIR / "downloads" / "PrepKampus-Android.apk",
        BASE_DIR / "mobile" / "build" / "app" / "outputs" / "flutter-apk" / "app-release.apk",
        BASE_DIR / "mobile" / "build" / "app" / "outputs" / "flutter-apk" / "app-arm64-v8a-release.apk",
        BASE_DIR / "mobile" / "build" / "app" / "outputs" / "flutter-apk" / "app-debug.apk",
    ]
    for path in candidates:
        if path.exists() and path.is_file():
            return path
    return None


@app.get("/api/mobile-app/info")
def get_mobile_app_info():
    apk_path = _resolve_apk_path()
    size_bytes = apk_path.stat().st_size if apk_path else 0
    size_mb = round(size_bytes / (1024 * 1024), 1) if size_bytes else 42.8
    return {
        "available": apk_path is not None,
        "app_name": "PrepKampüs Mobil (Android)",
        "version": "2.4.0",
        "build_type": "Release (ARM64)",
        "filename": "PrepKampus-v2.4-Android.apk",
        "size_mb": size_mb,
        "min_android": "Android 8.0+ (API 26+)",
        "download_url": "/api/download/apk",
        "features": [
            "Web hesabınızla anlık Bulut Senkronizasyon (Kaldığınız yerden devam)",
            "İnternetsiz (Offline) Kelime Kartları, Sesli Telaffuz ve Gramer Pratik Modu",
            "Uyarlamalı Seviye Tespit Sınavı (A1–C2, internetsiz, en fazla 24 soru)",
            "Seviyene göre Günlük Görevler, görev serisi ve Kur Yolculuğu",
            "Konu Yolu: A1–C2 arası 240 gündelik hayat dersi, örnek konuşmalar, sesli pratik, kalp, yıldız ve XP",
            "26 Üniversite Muafiyet Deneme Sınavı (30 Soru/Kur) & 24 Akademik Dinleme (MP3)",
            "E-Devlet Öğrenci Belgesi Tarama ve AI Writing / Speaking Değerlendirme",
            "EVREN yapay zeka ile etkileşimli konuşma pratiği: Sesli sohbet ve anında geri bildirim",
            "Tam deneme kipi: Reading, Listening, Writing ve Speaking tek oturumda"
        ]
    }


@app.get("/api/download/apk")
def download_android_apk():
    apk_path = _resolve_apk_path()
    if not apk_path:
        raise HTTPException(
            status_code=404,
            detail="Android APK paketi şu an hazırlanıyor. Lütfen birkaç dakika sonra tekrar deneyin veya tarayıcıdan 'Ana Ekrana Ekle' (PWA) özelliğini kullanın."
        )
    return FileResponse(
        path=apk_path,
        media_type="application/vnd.android.package-archive",
        filename="PrepKampus-v2.4-Android.apk",
        headers={
            "Content-Disposition": 'attachment; filename="PrepKampus-v2.4-Android.apk"',
            "Cache-Control": "public, max-age=3600"
        }
    )


# --- Bağımsız Yönetici Paneli (Admin) API & Arayüz Uç Noktaları ---
import hmac as _hmac

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin").strip()
# Üretimde şifre YALNIZCA ortam değişkeninden gelir: koddaki varsayılan (depoda herkese açık)
# şifre canlıda asla kabul edilmez. Geliştirmede kolaylık için varsayılan kalır.
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip() or ("" if IS_PRODUCTION else "PrepMasterAdmin2026!")


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=80)
    password: str = Field(..., min_length=1, max_length=128)


class AdminStudentAccessRequest(BaseModel):
    unlocked_universities: List[str] = Field(default_factory=lambda: ["general"])
    primary_university_id: Optional[str] = Field(None, max_length=50)
    is_verified: Optional[bool] = None
    student_number: Optional[str] = Field(None, max_length=40)
    admin_note: Optional[str] = Field("", max_length=300)


class AdminPasswordResetRequest(BaseModel):
    new_password: str = Field(..., min_length=6, max_length=128)


def _admin_log(request: Request, action: str, target: Any = "", detail: str = "") -> None:
    """Yönetici işlemlerini kaydeder (kim, ne, kime, hangi IP'den). Kayıt hatası işlemi durdurmaz."""
    try:
        payload = verify_session_token(request.headers.get("Authorization", "").split(" ", 1)[-1].strip())
        admin = payload.get("username") or "admin"
    except Exception:
        admin = "admin"
    try:
        log_admin_action(action, str(target), detail, admin=admin, ip=get_client_ip(request))
    except Exception:
        pass


def _require_admin(request: Request) -> Dict[str, Any]:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yönetici oturumu gerekli."
        )
    payload = verify_session_token(auth_header.split(" ", 1)[1].strip())
    if payload.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu işlem yalnızca sistem yöneticileri içindir."
        )
    return payload


@app.post("/api/admin/login")
def admin_login_endpoint(req: AdminLoginRequest, request: Request):
    enforce_rate_limit(request, scope="admin_login", max_requests=8, window_seconds=60, identifier=req.username)
    # Kaba kuvvete karşı ikinci kat: aynı IP saatte en fazla 30 yönetici giriş denemesi
    enforce_rate_limit(request, scope="admin_login_hourly", max_requests=30, window_seconds=3600)
    if not ADMIN_PASSWORD:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Yönetici paneli yapılandırılmamış (ADMIN_PASSWORD ortam değişkeni eksik)."
        )
    user_ok = _hmac.compare_digest(req.username.strip().encode("utf-8"), ADMIN_USERNAME.encode("utf-8"))
    pass_ok = _hmac.compare_digest(req.password.encode("utf-8"), ADMIN_PASSWORD.encode("utf-8"))
    if not (user_ok and pass_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yönetici kullanıcı adı veya şifre hatalı."
        )
    token, expires_in = create_session_token(
        user_id=0,
        username=ADMIN_USERNAME,
        email="admin@prepmaster.local",
        role="admin",
        expires_in_hours=12
    )
    return {
        "success": True,
        "token": token,
        "expires_in": expires_in,
        "admin": {
            "username": ADMIN_USERNAME,
            "role": "admin"
        }
    }


@app.get("/api/admin/students")
def admin_get_students_endpoint(
    request: Request,
    search: str = Query("", max_length=120),
    university_id: str = Query("", max_length=50),
    verification: str = Query("", max_length=30)
):
    _require_admin(request)
    res = admin_list_students(
        search=search,
        university_filter=university_id,
        verification_filter=verification
    )
    res["universities"] = universities_data
    return res


@app.post("/api/admin/students/{target_user_id}/access")
def admin_update_student_access_endpoint(
    target_user_id: int,
    req: AdminStudentAccessRequest,
    request: Request,
    background_tasks: BackgroundTasks,
):
    _require_admin(request)
    res = admin_update_student_access(
        user_id=target_user_id,
        unlocked_universities=req.unlocked_universities,
        primary_university_id=req.primary_university_id,
        is_verified=req.is_verified,
        student_number=req.student_number,
        admin_note=req.admin_note or ""
    )
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("detail", "Öğrenci güncellenemedi."))
    _admin_log(request, "student_access", target_user_id,
               f"okullar={','.join(res.get('unlocked_universities', []))}; doğrulandı={'evet' if res.get('is_verified') else 'hayır'}")
    if email_configured() and res.get("is_verified"):
        prof = get_profile(target_user_id)
        if prof.get("email"):
            background_tasks.add_task(
                send_access_granted_email,
                prof["email"],
                prof.get("full_name") or prof.get("username") or "",
                res.get("unlocked_universities", []),
            )
    return res


@app.post("/api/admin/students/{target_user_id}/reset-password")
def admin_reset_student_password_endpoint(
    target_user_id: int,
    req: AdminPasswordResetRequest,
    request: Request
):
    _require_admin(request)
    res = admin_reset_student_password(user_id=target_user_id, new_password=req.new_password)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("detail", "Şifre güncellenemedi."))
    _admin_log(request, "student_password_reset", target_user_id)
    return res


@app.delete("/api/admin/students/{target_user_id}")
def admin_delete_student_endpoint(target_user_id: int, request: Request):
    _require_admin(request)
    # Hesap + tüm kişisel ilerleme tabloları silinir (KVKK silme talebi); ödeme ve onay kayıtları saklanır.
    res = admin_delete_user_everywhere(user_id=target_user_id)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("detail", "Öğrenci silinemedi."))
    _admin_log(request, "student_delete", target_user_id)
    return res


@app.get("/api/admin/students/{target_user_id}")
def admin_student_detail_endpoint(target_user_id: int, request: Request):
    _require_admin(request)
    detail = admin_student_detail(target_user_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Öğrenci bulunamadı.")
    return detail


@app.get("/admin")
def serve_admin_panel():
    return FileResponse(STATIC_DIR / "admin.html", media_type="text/html")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon_ico():
    fav_path = STATIC_DIR / "favicon.ico"
    if fav_path.exists():
        return FileResponse(fav_path, media_type="image/x-icon")
    raise HTTPException(status_code=404)


# --- Destek & KVKK Yasal Belgeler Uç Noktaları ---
SUPPORT_CONTACT_INFO = {
    "email": "destek@prepkampus.com",
    "phone": "05398381887",
    "phone_display": "0539 838 18 87",
    "phone_intl": "+905398381887",
    "whatsapp_url": "https://wa.me/905398381887",
    "data_controller": "Hasan Toprakcı",
    "platform": "PrepKampüs - Üniversite Hazırlık & Muafiyet Platformu",
    "kvkk_url": "/kvkk",
    "documents": [
        {"id": "kvkk-aydinlatma", "code": "PM-KVKK-01", "title": "6698 Sayılı KVKK Aydınlatma Metni"},
        {"id": "acik-riza", "code": "PM-KVKK-02", "title": "Açık Rıza Hakkında Bilgilendirme"},
        {"id": "ticari-ileti", "code": "PM-ILETI-09", "title": "Ticari Elektronik İleti Onay Metni"},
        {"id": "gizlilik-cerez", "code": "PM-KVKK-03", "title": "Gizlilik ve Veri Güvenliği Politikası"},
        {"id": "cerez-politikasi", "code": "PM-KVKK-03B", "title": "Çerez ve Tarayıcı Depolama Politikası"},
        {"id": "kullanici-sozlesmesi", "code": "PM-HUKUK-04", "title": "Kullanıcı Sözleşmesi ve Hizmet Koşulları"},
        {"id": "kvkk-basvuru", "code": "PM-KVKK-05", "title": "Veri Sahibi Başvurusu ve Hesap Silme"},
        {"id": "mesafeli-satis", "code": "PM-SATIS-07", "title": "Mesafeli Satış Sözleşmesi"},
        {"id": "iade-cayma", "code": "PM-SATIS-08", "title": "İptal, İade ve Cayma Koşulları"},
        {"id": "teslimat-kargo", "code": "PM-SATIS-09", "title": "Teslimat ve Kargo Koşulları"},
    ],
}


SUPPORT_CATEGORIES = {
    "Üniversite Erişim & Paket Tanımlama",
    "E-Devlet Öğrenci Belgesi Doğrulama",
    "Ödeme & Fatura İşlemleri",
    "Teknik Destek / Şifre İşlemleri",
    "KVKK Veri Sahibi / Hesap Silme Başvurusu",
    "Genel Destek",
}


class SupportTicketRequest(BaseModel):
    category: str = Field("general", max_length=60)
    full_name: Optional[str] = Field("", max_length=100)
    email: Optional[str] = Field("", max_length=120)
    phone: Optional[str] = Field("", max_length=40)
    message: str = Field(..., min_length=5, max_length=4000)

    @field_validator("category", "full_name", "email", "phone", "message", mode="before")
    @classmethod
    def _clean(cls, v):
        return sanitize_text(v, strip_tags=True)


@app.get("/api/support/info")
def get_support_info_endpoint():
    return SUPPORT_CONTACT_INFO


@app.post("/api/support/ticket")
def submit_support_ticket_endpoint(
    req: SupportTicketRequest,
    request: Request,
    background_tasks: BackgroundTasks,
):
    enforce_rate_limit(request, scope="support_ticket", max_requests=6, window_seconds=60)
    # Günlük tavan: bir IP günde en fazla 20 talep açabilir (seri gönderimle e-posta kotası tükenmesin)
    enforce_rate_limit(request, scope="support_ticket_daily", max_requests=20, window_seconds=86400)
    token_user = get_current_user_from_request(request)
    uid = token_user["user_id"] if token_user else None
    # Kategori serbest metin değil: e-posta konusuna/şablonuna yabancı metin (ör. bağlantı) girmesin
    category = req.category if req.category in SUPPORT_CATEGORIES else "Genel Destek"
    account_email = ""
    if token_user:
        profile = get_profile(uid) or {}
        account_email = (profile.get("email") or "").strip()
    sender_name = req.full_name or (token_user.get("username", "") if token_user else "")
    sender_email = req.email or account_email
    res = create_support_ticket(
        message=req.message,
        category=category,
        full_name=sender_name,
        email=sender_email,
        phone=req.phone or "",
        user_id=uid,
    )
    if email_configured() and res.get("ticket_id"):
        background_tasks.add_task(
            send_support_ticket_notification,
            res["ticket_id"],
            category,
            sender_name,
            sender_email,
            req.phone or "",
            req.message,
        )
        # "Alındı" e-postası YALNIZCA giriş yapmış öğrencinin kendi hesap adresine gider.
        # Eskiden formda yazılan her adrese gidiyordu: herkes formu başkalarına e-posta
        # göndermek (spam) ve günlük kotayı bitirmek için kullanabiliyordu.
        if account_email and "@" in account_email:
            background_tasks.add_task(
                send_support_ticket_receipt,
                account_email,
                res["ticket_id"],
                category,
            )
    return res


class AdminTestEmailRequest(BaseModel):
    to_email: Optional[str] = Field("", max_length=120)


@app.get("/api/admin/backup")
def admin_backup_download_endpoint(request: Request, background_tasks: BackgroundTasks):
    """
    Yönetici için anlık, tutarlı veritabanı yedeği indirir (gzip). Railway diski kaybolursa
    sunucudaki otomatik yedekler de gider; bu yüzden düzenli olarak bilgisayara indirilmelidir.
    """
    _require_admin(request)
    enforce_rate_limit(request, scope="admin_backup", max_requests=6, window_seconds=3600)
    import tempfile as _tempfile
    try:
        from backup import create_backup
    except ImportError:
        from backend.backup import create_backup
    tmp_dir = Path(_tempfile.mkdtemp(prefix="pm-yedek-"))
    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M")
    out = create_backup(target_dir=tmp_dir, name=f"prepmaster-yedek-{stamp}.db")
    background_tasks.add_task(lambda: __import__("shutil").rmtree(tmp_dir, ignore_errors=True))
    _admin_log(request, "backup_download", out.name)
    return FileResponse(out, media_type="application/gzip", filename=out.name)


@app.get("/api/admin/email/status")
def admin_email_status_endpoint(request: Request):
    _require_admin(request)
    return {**get_email_status(), "budget": get_email_budget()}


@app.post("/api/admin/email/test")
def admin_test_email_endpoint(req: AdminTestEmailRequest, request: Request):
    _require_admin(request)
    target = (req.to_email or "prepmasteryonetici@gmail.com").strip()
    if "@" not in target:
        raise HTTPException(status_code=400, detail="Geçerli bir hedef e-posta adresi giriniz.")
    result = send_email_verbose(
        to=target,
        priority="kritik",
        subject="PrepKampüs E-Posta Altyapısı Canlı Testi",
        text=(
            "Merhaba Hasan,\n\n"
            "PrepKampüs e-posta gönderim altyapısı başarıyla çalışıyor!\n"
            "Şifre sıfırlama, .edu.tr doğrulama kodları, hoş geldin mailleri ve destek bildirimleri aktif."
        ),
        html=(
            '<p style="color:#334155;font-size:14px">Merhaba <b>Hasan</b>,</p>'
            '<p style="color:#065f46;font-size:14px;background:#ecfdf5;border:1px solid #a7f3d0;padding:12px 16px;border-radius:12px">'
            '✓ PrepKampüs e-posta gönderim altyapısı canlı sunucuda başarıyla çalışıyor!</p>'
            '<p style="color:#475569;font-size:13px">Şifre sıfırlama, .edu.tr OTP doğrulama, hoş geldin mailleri ve Destek/KVKK bildirimleri aktif durumdadır.</p>'
        ),
    )
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result.get("error") or "Test e-postası gönderilemedi.")
    return result


@app.get("/api/admin/support-tickets")
def admin_get_support_tickets_endpoint(request: Request):
    _require_admin(request)
    return {"tickets": list_support_tickets(limit=100)}


# ---------------- Yönetici paneli: genel bakış, siparişler, destek, izinler, içerik, duyuru, kayıtlar ----------------

class AdminTicketUpdateRequest(BaseModel):
    status: Optional[str] = Field(None, max_length=20)
    admin_note: Optional[str] = Field(None, max_length=2000)


class AdminAnnouncementRequest(BaseModel):
    enabled: bool = False
    text: str = Field("", max_length=300)
    tone: str = Field("info", max_length=10)
    link_url: str = Field("", max_length=300)
    link_text: str = Field("", max_length=60)

    @field_validator("tone")
    @classmethod
    def _tone(cls, v):
        if v not in ("info", "success", "warning"):
            raise ValueError("Geçersiz duyuru tipi.")
        return v

    @field_validator("link_url")
    @classmethod
    def _link(cls, v):
        v = (v or "").strip()
        if v and not (v.startswith("https://") or (v.startswith("/") and not v.startswith("//"))):
            raise ValueError("Bağlantı https:// veya / ile başlamalı.")
        return v


class AdminQuestionOption(BaseModel):
    key: str = Field(..., min_length=1, max_length=2)
    text: str = Field(..., min_length=1, max_length=1000)


class AdminQuestionUpdateRequest(BaseModel):
    hidden: bool = False
    question: Optional[str] = Field(None, min_length=5, max_length=6000)
    options: Optional[List[AdminQuestionOption]] = Field(None, min_length=2, max_length=6)
    correct_answer: Optional[str] = Field(None, max_length=2)
    explanation_tr: Optional[str] = Field(None, max_length=3000)
    explanation_en: Optional[str] = Field(None, max_length=3000)
    note: str = Field("", max_length=300)


# ---------------- Panelden içerik ekleme ----------------
# Doğrulamalar data dosyalarındaki değişmezlerin aynısı. Panelden eklenen içerik
# öğrencilere dosyadakiyle AYNI yoldan gidiyor; burada gevşek davranırsak bozuk kayıt
# doğrudan sınava düşer.

ICERIK_KURLARI = ("A1", "A2", "B1", "B2", "C1", "C2")


class AdminYeniSoruRequest(BaseModel):
    university_id: str = Field(..., min_length=1, max_length=50)
    level: str = Field(..., min_length=2, max_length=2)
    category: str = Field(..., min_length=2, max_length=60)
    question: str = Field(..., min_length=5, max_length=6000)
    options: List[AdminQuestionOption] = Field(..., min_length=2, max_length=6)
    correct_answer: str = Field(..., min_length=1, max_length=2)
    explanation_tr: str = Field("", max_length=3000)
    explanation_en: str = Field("", max_length=3000)
    note: str = Field("", max_length=300)

    @field_validator("level")
    @classmethod
    def kur_gecerli(cls, v: str) -> str:
        v = (v or "").strip().upper()
        if v not in ICERIK_KURLARI:
            raise ValueError("Kur A1-C2 arasında olmalı.")
        return v


class AdminKabulEdilenCevap(BaseModel):
    text: str = Field(..., min_length=1, max_length=200)
    variants: List[str] = Field(default_factory=list, max_length=20)


class AdminOkumaAltSoru(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    # kısa cevap
    max_words: Optional[int] = Field(None, ge=1, le=20)
    accepted_answers: Optional[List[AdminKabulEdilenCevap]] = Field(None, min_length=1, max_length=10)
    # eşleştirme
    correct_answer: Optional[str] = Field(None, min_length=1, max_length=8)
    explanation_tr: str = Field("", max_length=2000)


class AdminOkumaSecenek(BaseModel):
    key: str = Field(..., min_length=1, max_length=8)
    text: str = Field(..., min_length=1, max_length=400)


class AdminYeniOkumaGoreviRequest(BaseModel):
    university_id: str = Field(..., min_length=1, max_length=50)
    level: str = Field(..., min_length=2, max_length=2)
    task_type: str = Field(..., min_length=4, max_length=20)
    title: str = Field(..., min_length=3, max_length=200)
    instruction: str = Field(..., min_length=10, max_length=2000)
    passage: str = Field(..., min_length=50, max_length=20000)
    choices: Optional[List[AdminOkumaSecenek]] = Field(None, min_length=2, max_length=12)
    questions: List[AdminOkumaAltSoru] = Field(..., min_length=1, max_length=15)
    note: str = Field("", max_length=300)

    @field_validator("level")
    @classmethod
    def kur_gecerli(cls, v: str) -> str:
        v = (v or "").strip().upper()
        if v not in ICERIK_KURLARI:
            raise ValueError("Kur A1-C2 arasında olmalı.")
        return v

    @field_validator("task_type")
    @classmethod
    def tip_gecerli(cls, v: str) -> str:
        v = (v or "").strip()
        if v not in ("short_answer", "matching"):
            raise ValueError("Görev tipi short_answer ya da matching olmalı.")
        return v


ANNOUNCEMENT_KEY = "site_announcement"


def _csv_response(rows: List[Dict[str, Any]], columns: List[str], filename: str) -> Response:
    import csv
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    for r in rows:
        cells = []
        for c in columns:
            v = r.get(c)
            v = "" if v is None else str(v)
            # CSV formül enjeksiyonuna karşı (Excel'de =, +, -, @ ile başlayan hücre çalıştırılmasın)
            if v[:1] in ("=", "+", "-", "@"):
                v = "'" + v
            cells.append(v)
        writer.writerow(cells)
    return Response(
        content="﻿" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/admin/overview")
def admin_overview_endpoint(request: Request):
    _require_admin(request)
    data = admin_overview()
    data["errors"] = error_summary()
    data["version"] = app_version()
    data["content"] = {
        "questions": len(questions_raw),
        "questions_live": len(questions_data),
        "lessons": sum(len(v) for v in lesson_path.topic_order.values()),
        "vocabulary": len(vocabulary_data),
        "listening": len(listening_data),
        "speaking": len(speaking_data),
        "writing_guides": len(writing_guides_data),
        "universities": len(universities_data),
    }
    data["system"] = {
        "paytr_configured": is_paytr_live_configured(),
        "email_configured": email_configured(),
        "demo_mode": DEMO_MODE,
        "production": IS_PRODUCTION,
        # EVREN durumu YALNIZCA bu yönetici ucunda; /api/config herkese açık, oraya konmaz.
        # Anahtarın KENDİSİ hiçbir yanıta girmez, yalnızca tanımlı olup olmadığı.
        "evren_configured": evren.yapilandirildi(),
        "evren_base_url": evren.base_url(),
        "evren_model": evren.model_adi(),
        # Anahtarın tanımlı olması çağrının ÇALIŞTIĞINI göstermiyor. Arka plan değerlendirmesi
        # sessizce düşerse öğrenci yine puan aldığı için kimse fark etmez; bu sayaçlar farkı
        # görünür kılıyor. İşçi hataları ayrıca Hatalar sekmesinde "Sunucu" filtresiyle görünür
        # (record_error("server", location="evren_isci")).
        **{f"evren_{k}": v for k, v in writing_evaluation_counts(EVREN_BAYATLIK_SN).items()},
        "evren_daily_max": EVREN_GUNLUK_AZAMI,
        **{f"konusma_{k}": v for k, v in speaking_session_counts().items()},
    }
    return data


@app.get("/api/admin/orders")
def admin_orders_endpoint(request: Request, status: str = Query("", max_length=20), search: str = Query("", max_length=120)):
    _require_admin(request)
    return admin_list_orders(status=status, search=search)


@app.get("/api/admin/tickets")
def admin_tickets_endpoint(request: Request, status: str = Query("", max_length=20)):
    _require_admin(request)
    return {"tickets": admin_list_tickets(status=status), "statuses": list(TICKET_STATUSES)}


@app.patch("/api/admin/tickets/{ticket_id}")
def admin_ticket_update_endpoint(ticket_id: int, req: AdminTicketUpdateRequest, request: Request):
    _require_admin(request)
    res = admin_update_ticket(ticket_id, req.status, req.admin_note)
    if not res.get("success"):
        raise HTTPException(status_code=400 if res.get("detail") == "Geçersiz durum." else 404, detail=res.get("detail"))
    _admin_log(request, "ticket_update", ticket_id, f"durum={req.status or '-'}")
    return res


@app.get("/api/admin/consents")
def admin_consents_endpoint(request: Request):
    _require_admin(request)
    marketing = admin_marketing_consents()
    unverified = len(admin_marketing_consents(verified_only=False)) - len(marketing)
    return {**admin_consent_summary(), "marketing_count": len(marketing), "marketing_unverified_count": unverified,
            "marketing": marketing[:200]}


@app.get("/api/admin/export/students.csv")
def admin_export_students_endpoint(request: Request):
    _require_admin(request)
    rows = admin_students_export_rows()
    _admin_log(request, "export_students", "", f"{len(rows)} satır")
    cols = list(rows[0].keys()) if rows else ["id", "email", "full_name"]
    return _csv_response(rows, cols, f"prepkampus-ogrenciler-{datetime.now(timezone.utc):%Y%m%d}.csv")


@app.get("/api/admin/export/marketing-consents.csv")
def admin_export_marketing_endpoint(request: Request):
    _require_admin(request)
    rows = admin_marketing_consents()
    _admin_log(request, "export_marketing_consents", "", f"{len(rows)} satır")
    return _csv_response(rows, ["id", "full_name", "email", "marketing_consent_at", "email_verified_at"],
                         f"prepkampus-ticari-ileti-onaylari-{datetime.now(timezone.utc):%Y%m%d}.csv")


@app.get("/api/admin/export/orders.csv")
def admin_export_orders_endpoint(request: Request):
    _require_admin(request)
    rows = admin_list_orders(limit=100000)["orders"]
    _admin_log(request, "export_orders", "", f"{len(rows)} satır")
    return _csv_response(rows, ["merchant_oid", "created_at", "status", "amount_try", "university_id", "user_id",
                                "full_name", "email", "failed_reason"],
                         f"prepkampus-siparisler-{datetime.now(timezone.utc):%Y%m%d}.csv")


@app.get("/api/site/announcement")
def public_announcement_endpoint():
    """Sitenin üstünde gösterilen duyuru (yönetici panelinden yönetilir)."""
    a = get_setting(ANNOUNCEMENT_KEY, {}) or {}
    if not a.get("enabled") or not (a.get("text") or "").strip():
        return {"enabled": False}
    return {k: a.get(k, "") for k in ("enabled", "text", "tone", "link_url", "link_text")}


@app.get("/api/admin/announcement")
def admin_get_announcement_endpoint(request: Request):
    _require_admin(request)
    return get_setting(ANNOUNCEMENT_KEY, {}) or {"enabled": False, "text": "", "tone": "info", "link_url": "", "link_text": ""}


@app.put("/api/admin/announcement")
def admin_set_announcement_endpoint(req: AdminAnnouncementRequest, request: Request):
    _require_admin(request)
    value = {**req.model_dump(), "text": req.text.strip()}
    set_setting(ANNOUNCEMENT_KEY, value)
    _admin_log(request, "announcement_update", "", f"açık={'evet' if req.enabled else 'hayır'}; {req.text[:80]}")
    return value


@app.get("/api/admin/questions")
def admin_questions_endpoint(
    request: Request,
    search: str = Query("", max_length=200),
    category: str = Query("", max_length=60),
    level: str = Query("", max_length=4),
    university_id: str = Query("", max_length=50),
    state: str = Query("", max_length=10),
    limit: int = Query(50, ge=1, le=200),
):
    _require_admin(request)
    overrides = list_question_overrides()
    q = search.strip().lower()
    items = []
    total = 0
    for item in questions_raw:
        ov = overrides.get(item.get("id"))
        if category and item.get("category") != category:
            continue
        if level and item.get("level") != level.upper():
            continue
        if university_id and item.get("university_id") != university_id:
            continue
        if state == "hidden" and not (ov and ov.get("hidden")):
            continue
        if state == "edited" and not (ov and ov.get("patch")):
            continue
        if q and q not in (item.get("id", "") + " " + item.get("question", "")).lower():
            continue
        total += 1
        if len(items) < limit:
            items.append({**item, **(ov or {}).get("patch", {}), "_override": ov, "_original": item if ov else None})
    from collections import Counter
    by_cat = Counter(x.get("category") for x in questions_raw)
    return {
        "questions": items,
        "total": total,
        "hidden_count": sum(1 for o in overrides.values() if o.get("hidden")),
        "edited_count": sum(1 for o in overrides.values() if o.get("patch")),
        "categories": sorted(by_cat.items(), key=lambda kv: -kv[1]),
        "matrix": _question_matrix(),
    }


def _question_matrix() -> Dict[str, Dict[str, int]]:
    m: Dict[str, Dict[str, int]] = {}
    for x in questions_raw:
        m.setdefault(x.get("category") or "?", {}).setdefault(x.get("level") or "?", 0)
        m[x.get("category") or "?"][x.get("level") or "?"] += 1
    return m


@app.put("/api/admin/questions/{question_id}")
def admin_update_question_endpoint(question_id: str, req: AdminQuestionUpdateRequest, request: Request):
    _require_admin(request)
    original = next((x for x in questions_raw if x.get("id") == question_id), None)
    if not original:
        raise HTTPException(status_code=404, detail="Soru bulunamadı.")
    patch: Dict[str, Any] = {}
    for field in ("question", "correct_answer", "explanation_tr", "explanation_en"):
        val = getattr(req, field)
        if val is not None and val != original.get(field):
            patch[field] = val
    if req.options is not None:
        opts = [o.model_dump() for o in req.options]
        if len({o["key"] for o in opts}) != len(opts):
            raise HTTPException(status_code=422, detail="Şık harfleri tekrar edemez.")
        if opts != original.get("options"):
            patch["options"] = opts
    keys = {o["key"] for o in (patch.get("options") or original.get("options") or [])}
    answer = patch.get("correct_answer", original.get("correct_answer"))
    if answer not in keys:
        raise HTTPException(status_code=422, detail="Doğru cevap şıklardan biri olmalı.")
    save_question_override(question_id, req.hidden, patch, req.note)
    rebuild_questions_data()
    _admin_log(request, "question_update", question_id,
               f"gizli={'evet' if req.hidden else 'hayır'}; alanlar={','.join(patch) or '-'}; {req.note[:80]}")
    return {"success": True, "hidden": req.hidden, "patched_fields": sorted(patch)}


def _icerik_kimligi(onek: str) -> str:
    """Çakışmayan kimlik üretir. Önek bilerek yeni: mevcut testler q-uni-/q-orj-/q-kel-/q-gen-
    öneklerine göre filtreliyor, panelden eklenen içerik o denetimlere girmemeli."""
    mevcut = _all_question_map()
    gorev_kimlikleri = {t.get("id") for t in reading_tasks_data}
    for _ in range(50):
        aday = f"{onek}{_uuid.uuid4().hex[:10]}"
        if aday not in mevcut and aday not in gorev_kimlikleri:
            return aday
    raise HTTPException(status_code=500, detail="Kimlik üretilemedi, tekrar deneyin.")


def _universite_dogrula(uid: str) -> str:
    uid = (uid or "").strip()
    if uid not in {u.get("id") for u in universities_data}:
        raise HTTPException(status_code=422, detail="Bilinmeyen üniversite.")
    return uid


def _soru_govdesi(req: AdminYeniSoruRequest, item_id: str) -> Dict[str, Any]:
    secenekler = [o.model_dump() for o in req.options]
    anahtarlar = [o["key"].strip().upper() for o in secenekler]
    if len(set(anahtarlar)) != len(anahtarlar):
        raise HTTPException(status_code=422, detail="Şık harfleri tekrar edemez.")
    secenekler = [{"key": k, "text": o["text"].strip()} for k, o in zip(anahtarlar, secenekler)]
    dogru = req.correct_answer.strip().upper()
    if dogru not in anahtarlar:
        raise HTTPException(status_code=422, detail="Doğru cevap şıklardan biri olmalı.")
    govde = {
        "id": item_id,
        "university_id": _universite_dogrula(req.university_id),
        "level": req.level,
        "category": req.category.strip(),
        "question": req.question.strip(),
        "options": secenekler,
        "correct_answer": dogru,
    }
    if req.explanation_tr.strip():
        govde["explanation_tr"] = req.explanation_tr.strip()
    if req.explanation_en.strip():
        govde["explanation_en"] = req.explanation_en.strip()
    return govde


def _okuma_govdesi(req: AdminYeniOkumaGoreviRequest, item_id: str) -> Dict[str, Any]:
    """reading_tasks.json'daki şemanın aynısını kurar ve aynı değişmezleri zorlar."""
    govde: Dict[str, Any] = {
        "id": item_id,
        "university_id": _universite_dogrula(req.university_id),
        "level": req.level,
        "category": "Reading Task",
        "task_type": req.task_type,
        "title": req.title.strip(),
        "instruction": req.instruction.strip(),
        "passage": req.passage.strip(),
    }
    ayirici = "__q" if req.task_type == "short_answer" else "__"

    if req.task_type == "matching":
        if not req.choices:
            raise HTTPException(status_code=422, detail="Eşleştirme görevinde seçenek listesi zorunlu.")
        anahtarlar = [c.key.strip() for c in req.choices]
        if len(set(anahtarlar)) != len(anahtarlar):
            raise HTTPException(status_code=422, detail="Seçenek anahtarları tekrar edemez.")
        govde["allow_reuse"] = False
        govde["choices"] = [{"key": k, "text": c.text.strip()} for k, c in zip(anahtarlar, req.choices)]
    else:
        anahtarlar = []

    sorular = []
    dogrular = []
    for i, alt in enumerate(req.questions, 1):
        sq: Dict[str, Any] = {
            "id": f"{item_id}{ayirici}{i}",
            "question_type": req.task_type,
            "question": alt.question.strip(),
        }
        if req.task_type == "short_answer":
            if not alt.accepted_answers:
                raise HTTPException(status_code=422, detail=f"{i}. soruda kabul edilen cevap yok.")
            kabul = []
            for a in alt.accepted_answers:
                oge: Dict[str, Any] = {"text": a.text.strip()}
                varyant = [v.strip() for v in (a.variants or []) if v.strip()]
                if varyant:
                    oge["variants"] = varyant
                kabul.append(oge)
            azami = int(alt.max_words or 4)
            # Uç, azami kelimeyi AŞAN cevabı puanlamadan 422 ile reddediyor. Azamiden uzun bir
            # kabul edilen cevap yazılırsa o cevap hiçbir zaman eşleşemez; burada yakalanmazsa
            # yönetici sorunu ancak öğrenci yanlış puan aldığında fark eder.
            for k in kabul:
                for metin in [k["text"]] + list(k.get("variants") or []):
                    if len(metin.split()) > azami:
                        raise HTTPException(
                            status_code=422,
                            detail=f"{i}. soru: \"{metin}\" {len(metin.split())} kelime ama azami {azami}. "
                                   f"Azami kelime sayısını artırın ya da bu cevabı kısaltın.")
            sq["max_words"] = azami
            sq["ignore_articles"] = True
            sq["accepted_answers"] = kabul
            # Gösterim kopyası ilk kabul edilen cevapla AYNI olmalı (test_reading_tasks bunu kilitliyor).
            sq["correct_answer"] = kabul[0]["text"]
        else:
            dogru = (alt.correct_answer or "").strip()
            if dogru not in anahtarlar:
                raise HTTPException(status_code=422, detail=f"{i}. sorunun doğru cevabı seçenekler arasında değil.")
            sq["correct_answer"] = dogru
            dogrular.append(dogru)
        if alt.explanation_tr.strip():
            sq["explanation_tr"] = alt.explanation_tr.strip()
        # options alanı HİÇ konmaz: istemcideki "desteklenmiyor" koruması yanlış dalda çalışır.
        sorular.append(sq)

    if req.task_type == "matching" and len(set(dogrular)) != len(dogrular):
        raise HTTPException(status_code=422, detail="allow_reuse kapalı: aynı seçenek iki kez doğru olamaz.")
    govde["questions"] = sorular
    return govde


@app.get("/api/admin/content/items")
def admin_icerik_listesi(request: Request, kind: str = Query("", max_length=20)):
    """Panelden eklenen içerikler. kind: question | reading_task (boşsa hepsi)."""
    _require_admin(request)
    if kind and kind not in ("question", "reading_task"):
        raise HTTPException(status_code=422, detail="Bilinmeyen içerik türü.")
    kayitlar = list_content_items(kind)
    return {
        "items": kayitlar,
        "counts": {
            "question": sum(1 for k in kayitlar if k["kind"] == "question") if not kind else
                        (len(kayitlar) if kind == "question" else 0),
            "reading_task": sum(1 for k in kayitlar if k["kind"] == "reading_task") if not kind else
                            (len(kayitlar) if kind == "reading_task" else 0),
        },
        "bank": {"questions": len(questions_raw), "reading_tasks": len(reading_tasks_raw)},
    }


@app.post("/api/admin/content/questions")
def admin_soru_ekle(req: AdminYeniSoruRequest, request: Request):
    yonetici = _require_admin(request)
    item_id = _icerik_kimligi("q-adm-")
    govde = _soru_govdesi(req, item_id)
    save_content_item(item_id, "question", govde, note=req.note, created_by=yonetici.get("username", ""))
    rebuild_questions_data()
    _admin_log(request, "content_add", item_id, f"soru; {govde['university_id']}/{govde['level']}; {req.note[:80]}")
    return {"success": True, "id": item_id, "item": govde}


@app.put("/api/admin/content/questions/{item_id}")
def admin_soru_guncelle(item_id: str, req: AdminYeniSoruRequest, request: Request):
    _require_admin(request)
    mevcut = get_content_item(item_id)
    if not mevcut or mevcut["kind"] != "question":
        raise HTTPException(status_code=404, detail="Panelden eklenmiş böyle bir soru yok.")
    govde = _soru_govdesi(req, item_id)
    save_content_item(item_id, "question", govde, hidden=mevcut["hidden"], note=req.note,
                      created_by=mevcut["created_by"])
    rebuild_questions_data()
    _admin_log(request, "content_update", item_id, f"soru; {req.note[:80]}")
    return {"success": True, "id": item_id, "item": govde}


@app.post("/api/admin/content/reading-tasks")
def admin_okuma_gorevi_ekle(req: AdminYeniOkumaGoreviRequest, request: Request):
    yonetici = _require_admin(request)
    item_id = _icerik_kimligi("rt-adm-")
    govde = _okuma_govdesi(req, item_id)
    save_content_item(item_id, "reading_task", govde, note=req.note, created_by=yonetici.get("username", ""))
    rebuild_reading_tasks_data()
    _admin_log(request, "content_add", item_id,
               f"okuma görevi; {govde['university_id']}/{govde['level']}; {req.task_type}; {req.note[:60]}")
    return {"success": True, "id": item_id, "item": govde}


@app.put("/api/admin/content/reading-tasks/{item_id}")
def admin_okuma_gorevi_guncelle(item_id: str, req: AdminYeniOkumaGoreviRequest, request: Request):
    _require_admin(request)
    mevcut = get_content_item(item_id)
    if not mevcut or mevcut["kind"] != "reading_task":
        raise HTTPException(status_code=404, detail="Panelden eklenmiş böyle bir okuma görevi yok.")
    govde = _okuma_govdesi(req, item_id)
    save_content_item(item_id, "reading_task", govde, hidden=mevcut["hidden"], note=req.note,
                      created_by=mevcut["created_by"])
    rebuild_reading_tasks_data()
    _admin_log(request, "content_update", item_id, f"okuma görevi; {req.note[:80]}")
    return {"success": True, "id": item_id, "item": govde}


@app.post("/api/admin/content/items/{item_id}/hidden")
def admin_icerik_gizle(item_id: str, request: Request, hidden: bool = Query(True)):
    """Panelden eklenen içeriği yayından kaldırır ya da geri alır (silmez)."""
    _require_admin(request)
    mevcut = get_content_item(item_id)
    if not mevcut:
        raise HTTPException(status_code=404, detail="İçerik bulunamadı.")
    save_content_item(item_id, mevcut["kind"], mevcut["payload"], hidden=hidden,
                      note=mevcut["note"] or "", created_by=mevcut["created_by"])
    _yeniden_kur(mevcut["kind"])
    _admin_log(request, "content_hidden", item_id, f"{mevcut['kind']}; gizli={'evet' if hidden else 'hayır'}")
    return {"success": True, "id": item_id, "hidden": hidden}


@app.delete("/api/admin/content/items/{item_id}")
def admin_icerik_sil(item_id: str, request: Request):
    """KALICI siler. Öğrencilerin o içeriğe verdiği cevap kayıtları (hata kasası, ilerleme)
    kimliğe bağlı olduğu için silinmez, yalnızca karşılığı olmayan kayıt haline gelir."""
    _require_admin(request)
    mevcut = get_content_item(item_id)
    if not mevcut:
        raise HTTPException(status_code=404, detail="İçerik bulunamadı.")
    delete_content_item(item_id)
    _yeniden_kur(mevcut["kind"])
    _admin_log(request, "content_delete", item_id, mevcut["kind"])
    return {"success": True, "id": item_id}


def _yeniden_kur(kind: str) -> None:
    if kind == "question":
        rebuild_questions_data()
    else:
        rebuild_reading_tasks_data()


@app.get("/api/admin/audit-log")
def admin_audit_log_endpoint(request: Request, limit: int = Query(200, ge=1, le=1000)):
    _require_admin(request)
    return {"entries": list_audit_log(limit)}


# ---------------- İzleme: sağlık kontrolü, istemci hataları, yönetici hata listesi ----------------

@app.get("/api/health")
def health_endpoint():
    """Dış izleme (GitHub Actions) ve Railway sağlık kontrolü için: sürüm (commit) + veritabanı durumu."""
    db_ok = database_ok()
    body = {
        "status": "ok" if db_ok else "degraded",
        "version": app_version(),
        "started_at": STARTED_AT.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "uptime_seconds": int((datetime.now(timezone.utc) - STARTED_AT).total_seconds()),
        "database": "ok" if db_ok else "error",
    }
    return JSONResponse(body, status_code=200 if db_ok else 503, headers={"Cache-Control": "no-store"})


class ClientErrorReport(BaseModel):
    kind: str = Field("web", max_length=10)
    message: str = Field(..., min_length=1, max_length=1000)
    source: str = Field("", max_length=500)
    line: Optional[int] = Field(None, ge=0, le=10_000_000)
    column: Optional[int] = Field(None, ge=0, le=10_000_000)
    stack: str = Field("", max_length=8000)
    page: str = Field("", max_length=500)
    app_version: str = Field("", max_length=40)


# Tarayıcı eklentileri ve dış betiklerden gelen, bizimle ilgisi olmayan gürültü
_CLIENT_ERROR_NOISE = (
    "script error", "resizeobserver loop", "chrome-extension://", "moz-extension://", "safari-extension://",
    "non-error promise rejection captured", "load failed", "the operation was aborted",
    # Instagram/Facebook uygulama içi tarayıcısının (Android) sayfaya eklediği köprü betiği;
    # tarayıcı kapanınca "Java object is gone" verir. Kaynağı iabjs://...
    "iabjs://", "java object is gone",
)


@app.post("/api/client-errors")
def client_error_endpoint(report: ClientErrorReport, request: Request):
    """Tarayıcı ve mobil uygulamanın yakaladığı hatalar. Girişsiz de kabul edilir; IP başına sınırlı."""
    enforce_rate_limit(request, scope="client_errors", max_requests=30, window_seconds=600)
    kind = report.kind if report.kind in ("web", "mobile") else "web"
    haystack = f"{report.message} {report.source} {report.stack[:300]}".lower()
    if any(noise in haystack for noise in _CLIENT_ERROR_NOISE):
        return {"ok": True, "ignored": True}
    # Kaynağı bizim adresimiz olmayan web hataları (başka site, uygulama içi tarayıcı
    # betikleri gibi http dışı şemalar) bizim kodumuzdan gelmiyor; kaydedilmez.
    if kind == "web" and report.source:
        own = report.source.startswith(("https://prepkampus.com", "https://www.prepkampus.com", "http://localhost", "http://127.0.0.1"))
        if not own:
            return {"ok": True, "ignored": True}
    location = path_only_for_location(report.source, report.line, report.column)
    token_user = get_current_user_from_request(request)
    event = record_error(
        kind, report.message, report.stack, location=location, path=report.page,
        user_id=(token_user or {}).get("user_id"), user_agent=request.headers.get("user-agent", ""),
        version=report.app_version or ("web" if kind == "web" else ""),
    )
    send_error_alert(event, kind, report.message, location, _alert_admin)
    return {"ok": True, "id": event["id"]}


def path_only_for_location(source: str, line: Optional[int], column: Optional[int]) -> str:
    from monitoring import path_only
    loc = path_only(source)
    if line:
        loc += f":{line}"
        if column:
            loc += f":{column}"
    return loc


@app.get("/api/admin/errors")
def admin_errors_endpoint(request: Request, status: str = Query("open", max_length=10), kind: str = Query("", max_length=10)):
    _require_admin(request)
    return {"errors": list_errors(status=status, kind=kind), "summary": error_summary(), "version": app_version()}


class AdminErrorResolveRequest(BaseModel):
    resolved: bool = True


@app.post("/api/admin/errors/{error_id}/resolve")
def admin_resolve_error_endpoint(error_id: int, req: AdminErrorResolveRequest, request: Request):
    _require_admin(request)
    if not resolve_error(error_id, req.resolved):
        raise HTTPException(status_code=404, detail="Hata kaydı bulunamadı.")
    _admin_log(request, "error_resolve", error_id, "çözüldü" if req.resolved else "yeniden açıldı")
    return {"success": True}


# ---------------- Haftalık XP ligi ----------------

def _uni_name(uid_: str) -> str:
    u = next((x for x in universities_data if x.get("id") == uid_), None)
    return (u or {}).get("short_name") or (u or {}).get("name") or uid_


@app.get("/api/league")
def league_status(request: Request):
    uid = _current_user_id(request)
    league_mod.settle_due_weeks()
    view = league_mod.league_view(uid, league_mod.league_for_user(get_profile(uid) or {}))
    view["league_name"] = "Genel" if view["league"] == "general" else _uni_name(view["league"])
    view["rewards"] = [{**r, **{f"week_{k}": v for k, v in league_mod.week_bounds(r["week"]).items()},
                        "league_name": _uni_name(r["league"]),
                        "reward_university_name": _uni_name(r["reward_university"]) if r.get("reward_university") else None}
                       for r in league_mod.user_rewards(uid)]
    return view


class LeagueJoinRequest(BaseModel):
    nickname: str = Field(..., min_length=1, max_length=40)
    accept_terms: bool = False


@app.post("/api/league/join")
def league_join(req: LeagueJoinRequest, request: Request):
    uid = _current_user_id(request)
    if not req.accept_terms:
        raise HTTPException(status_code=400, detail="Lige katılmak için katılım koşullarını kabul etmelisin.")
    res = league_mod.join_league(uid, req.nickname, league_mod.league_for_user(get_profile(uid) or {}))
    if not res["ok"]:
        raise HTTPException(status_code=400, detail=res["detail"])
    record_consents(uid, [{"doc_key": "lig_kosullari", "doc_version": league_mod.TERMS_VERSION,
                           "action": "accepted", "channel": "web"}],
                    get_client_ip(request), request.headers.get("user-agent", ""))
    return league_status(request)


@app.post("/api/league/leave")
def league_leave(request: Request):
    uid = _current_user_id(request)
    league_mod.leave_league(uid)
    return league_status(request)


class LeagueRedeemRequest(BaseModel):
    university_id: str = Field(..., min_length=2, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")


@app.post("/api/league/rewards/{result_id}/redeem")
def league_redeem(result_id: int, req: LeagueRedeemRequest, request: Request):
    uid = _current_user_id(request)
    if req.university_id == "general" or not any(u.get("id") == req.university_id for u in universities_data):
        raise HTTPException(status_code=400, detail="Geçerli bir üniversite seç.")
    if check_university_access(uid, req.university_id):
        raise HTTPException(status_code=409, detail="Bu üniversitenin paketi zaten açık; başka bir üniversite seç.")
    res = league_mod.redeem_reward(uid, result_id, req.university_id)
    if not res["ok"]:
        raise HTTPException(status_code=res["code"], detail=res["detail"])
    return {"success": True, "university_id": req.university_id, "university_name": _uni_name(req.university_id),
            "unlocked_universities": res["unlocked_universities"]}


@app.get("/api/admin/league")
def admin_league(request: Request, status: str = Query("pending", max_length=10)):
    _require_admin(request)
    league_mod.settle_due_weeks()
    rows = league_mod.list_results(status)
    profiles: Dict[int, Dict[str, Any]] = {}
    for r in rows:
        if r["user_id"] not in profiles:
            profiles[r["user_id"]] = get_profile(r["user_id"]) or {}
        p = profiles[r["user_id"]]
        r["full_name"] = p.get("full_name") or ""
        r["email"] = p.get("email") or ""
        r["league_name"] = "Genel" if r["league"] == "general" else _uni_name(r["league"])
        if r.get("reward_university"):
            r["reward_university_name"] = _uni_name(r["reward_university"])
    return {"results": rows, "winners_per_league": league_mod.LEAGUE_WINNERS,
            "min_players": league_mod.LEAGUE_MIN_PLAYERS, "reward": league_mod.REWARD_LABEL}


class AdminLeagueDecisionRequest(BaseModel):
    approve: bool
    note: str = Field("", max_length=300)


@app.post("/api/admin/league/results/{result_id}")
def admin_league_decide(result_id: int, req: AdminLeagueDecisionRequest, request: Request):
    _require_admin(request)
    row = league_mod.decide_result(result_id, req.approve, req.note)
    if not row:
        raise HTTPException(status_code=404, detail="Sonuç bulunamadı ya da ödül zaten kullanılmış.")
    _admin_log(request, "league_decision", result_id,
               f"{row['week']} {row['league']} {row['rank']}. sıra: {'onaylandı' if req.approve else 'reddedildi'}")
    return {"success": True, "result": row}


@app.api_route("/kvkk", methods=["GET", "HEAD"])
@app.api_route("/destek", methods=["GET", "HEAD"])
def serve_kvkk_page():
    return FileResponse(STATIC_DIR / "kvkk.html", media_type="text/html")


# Ödeme kuruluşu incelemesi ve kullanıcılar için kısa, ayrı adresler (hepsi /kvkk içindeki bölümlere gider).
LEGAL_SHORTCUTS = {
    "/iletisim": "iletisim",
    "/teslimat-ve-kargo": "teslimat-kargo",
    "/iptal-ve-iade": "iade-cayma",
    "/mesafeli-satis-sozlesmesi": "mesafeli-satis",
    "/on-bilgilendirme-formu": "on-bilgilendirme",
}


def _legal_shortcut(anchor: str):
    def handler():
        # Kalıcı (301): bu kısa adresler hep aynı bölüme gider; arama motoru adresi /kvkk'ya birleştirsin.
        return RedirectResponse(f"/kvkk#{anchor}", status_code=301)
    return handler


for _path, _anchor in LEGAL_SHORTCUTS.items():
    app.add_api_route(_path, _legal_shortcut(_anchor), methods=["GET"], include_in_schema=False)


@app.api_route("/robots.txt", response_class=PlainTextResponse, methods=["GET", "HEAD"])
def serve_robots_txt(request: Request):
    return PlainTextResponse(build_robots_txt(resolve_site_url(request)))


@app.api_route("/sitemap.xml", methods=["GET", "HEAD"])
def serve_sitemap_xml(request: Request):
    xml = build_sitemap_xml(resolve_site_url(request), universities_data)
    return Response(content=xml, media_type="application/xml")


@app.api_route("/llms.txt", response_class=PlainTextResponse, methods=["GET", "HEAD"])
def serve_llms_txt(request: Request):
    return PlainTextResponse(build_llms_txt(resolve_site_url(request), universities_data))


@app.api_route("/sinavlar", response_class=HTMLResponse, methods=["GET", "HEAD"])
def serve_exams_hub(request: Request):
    counts = compute_counts_by_uni(questions_data, listening_data, speaking_data)
    html_str = render_exams_hub_html(resolve_site_url(request), universities_data, counts)
    return HTMLResponse(content=html_str)


@app.api_route("/universite/{uni_id}", response_class=HTMLResponse, methods=["GET", "HEAD"])
def serve_university_seo_page(uni_id: str, request: Request):
    uni = next((u for u in universities_data if u.get("id") == uni_id), None)
    if not uni:
        raise HTTPException(status_code=404, detail="Üniversite bulunamadı.")
    counts = compute_counts_by_uni(questions_data, listening_data, speaking_data)
    html_str = render_university_seo_html(
        resolve_site_url(request),
        uni,
        universities_data,
        counts.get(uni_id, {"questions": 0, "listening": 0, "speaking": 0}),
    )
    return HTMLResponse(content=html_str)


# --- Static files ---
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.api_route("/", methods=["GET", "HEAD"])
def serve_index(request: Request):
    verif_meta = get_google_verification_meta()
    env_site = os.getenv("SITE_URL", "").strip().rstrip("/")
    if verif_meta or (env_site and env_site != DEFAULT_PUBLIC_URL):
        html_str = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        if env_site:
            html_str = html_str.replace(DEFAULT_PUBLIC_URL, env_site)
        if verif_meta:
            html_str = html_str.replace("</head>", f"  {verif_meta}\n</head>", 1)
        return HTMLResponse(content=html_str)
    return FileResponse(STATIC_DIR / "index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8050, reload=True)
