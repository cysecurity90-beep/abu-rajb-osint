import os
import urllib.parse
from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import phonenumbers
from phonenumbers import geocoder, carrier, timezone

app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["120 per hour"],
    storage_uri="memory://"
)

def get_number_type_name(num_type):
    types = {
        phonenumbers.PhoneNumberType.MOBILE: "جوال (Mobile)",
        phonenumbers.PhoneNumberType.FIXED_LINE: "أرضي (Fixed Line)",
        phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "أرضي أو جوال",
        phonenumbers.PhoneNumberType.TOLL_FREE: "مجاني (Toll Free)",
        phonenumbers.PhoneNumberType.VOIP: "اتصال عبر الإنترنت (VoIP)",
        phonenumbers.PhoneNumberType.PREMIUM_RATE: "تعرفة مميزة (Premium)",
    }
    return types.get(num_type, "غير محدد")

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/sw.js")
def service_worker():
    return send_from_directory("static", "sw.js", mimetype="application/javascript")

@app.route("/api/analyze", methods=["POST"])
@limiter.limit("20 per minute")
def analyze():
    data = request.get_json(silent=True) or {}
    raw_number = (data.get("phone") or "").strip()
    raw_name = (data.get("name") or "").strip()

    if not raw_number:
        return jsonify({"error": "يرجى إدخال رقم هاتف مع رمز الدولة، مثل +9639xxxxxxxx"}), 400

    try:
        normalized = raw_number if raw_number.startswith("+") else f"+{raw_number}"
        parsed = phonenumbers.parse(normalized, None)
        is_valid = phonenumbers.is_valid_number(parsed)
        is_possible = phonenumbers.is_possible_number(parsed)

        if not is_possible:
            return jsonify({"error": "الرقم غير صالح من حيث الطول أو الصيغة."}), 400

        e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        plain = e164.replace("+", "")
        intl = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
        national = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL)
        region_code = (phonenumbers.region_code_for_number(parsed) or "sy").lower()

        location = geocoder.description_for_number(parsed, "ar") or "غير متوفر"
        operator = carrier.name_for_number(parsed, "en") or "غير متوفر"
        zones = list(timezone.time_zones_for_number(parsed))
        num_type = get_number_type_name(phonenumbers.number_type(parsed))

        q_exact = urllib.parse.quote(f'"{e164}"')
        q_plain = urllib.parse.quote(plain)
        q_local = urllib.parse.quote(national.replace(" ", ""))

        osint_links = [
            {"label": "بحث معرف الاسم 1", "url": "https://t.me/Truecallertobot"},
            {"label": "بحث معرف الاسم 2", "url": "https://t.me/whocallerv5Bot"},
            {"label": "تحميل تطبيق هوية المتصل (Google Play)", "url": "https://play.google.com/store/apps/details?id=com.whos.teamdevcallingme"},
            {"label": "فحص في Sync.me", "url": f"https://sync.me/search/?number={urllib.parse.quote(e164)}"},
            {"label": "فتح في واتساب", "url": f"https://wa.me/{plain}"},
            {"label": "فتح في تليجرام", "url": f"https://t.me/{e164}"},
            {"label": "بحث فيسبوك (Google)", "url": f"https://www.google.com/search?q=site:facebook.com+({q_exact}+OR+{q_plain})"},
            {"label": "بحث تليجرام (Google)", "url": f"https://www.google.com/search?q=site:t.me+({q_exact}+OR+{q_plain})"},
            {"label": "بحث Google شامل", "url": f"https://www.google.com/search?q={q_exact}+OR+{q_plain}+OR+{q_local}"},
        ]

        if raw_name:
            q_name = urllib.parse.quote(f'"{raw_name}"')
            osint_links.insert(0, {
                "label": f"بحث الرقم + الاسم ({raw_name})",
                "url": f"https://www.google.com/search?q=({q_exact}+OR+{q_plain})+AND+{q_name}"
            })
            osint_links.insert(1, {
                "label": f"بحث الاسم في فيسبوك",
                "url": f"https://www.google.com/search?q=site:facebook.com+{q_name}"
            })

        return jsonify({
            "valid": is_valid,
            "e164": e164,
            "international": intl,
            "national": national,
            "country_code": f"+{parsed.country_code}",
            "location": location,
            "carrier": operator,
            "timezones": zones,
            "type": num_type,
            "osint_links": osint_links
        })
    except phonenumbers.NumberParseException:
        return jsonify({"error": "تعذّر تحليل الرقم. تأكد من كتابة رمز الدولة بشكل صحيح."}), 400

@app.errorhandler(429)
def ratelimit_handler(e):
    return jsonify({"error": "تم تجاوز الحد المسموح من الطلبات. حاول بعد دقيقة."}), 429

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
