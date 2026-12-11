# 71wm AI Weather Model

منصة Streamlit لمتابعة الطقس في دولة الإمارات: الأمطار الرعدية، الضباب، سحب الكوس والرذاذ، الشمال، حالة البحر، الغبار، ومؤشر النينيو/النينيا.

## التشغيل المحلي

```powershell
cd JM72-Weather-Model
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

على macOS / Linux استبدل سطر التفعيل بـ `source .venv/bin/activate`.

## ماذا تعرض المنصة

| التبويب | المحتوى |
|---|---|
| لوحة التحكم | المخاطر الحالية والتحذيرات النشطة |
| التنبؤ | خرائط الاحتمالات لخمسة أيام حسب اليوم والساعة |
| المحطات | جدول المحطات للوقت المحدد ورصد METAR |
| النشرة الجوية | نشرة نصية وحالة البحر والموج |
| النينيو | مؤشر ONI من NOAA وأثره المحتمل على الخليج |
| النماذج والغبار | مقارنة أمطار النماذج وتوقعات الغبار |
| بوابة الثقافة | سجلات المناخ الوطنية لهذا اليوم وصور الظواهر الجوية |

## مصادر البيانات وطريقة الدمج

- البيانات الساعية من [Open-Meteo](https://open-meteo.com/) لثلاثة نماذج: ECMWF IFS و GFS و ICON.
- **العواصف**: يُعتمد ECMWF أولاً، و**الرذاذ/المطر**: يُعتمد ICON أولاً، وبقية القيم متوسط النماذج الثلاثة.
- الرصد الفعلي من [METAR](https://aviationweather.gov/) يعدّل احتمالات اليوم (يرفعها عند رصد عاصفة أو ضباب ويخفّضها عند غياب الرصد واختلاف النماذج).
- مؤشر النينيو من [NOAA CPC ONI](https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt).

المنطق الحالي قواعد مناخية (CAPE، الرطوبة، معدل التناقص، الرياح) وليس نموذجاً مدرَّباً. علاقة النينيو بأمطار الإمارات إحصائية وليست حتمية.

## المتغيرات البيئية (اختيارية)

| المتغير | الاستخدام |
|---|---|
| `OPEN_METEO_API_KEY` | مفتاح Open-Meteo التجاري؛ بدونه تُستخدم الواجهة المجانية |
| `WINDY_API_KEY` | نقاط Windy (ECMWF) |
| `NTFY_TOPIC` / `NTFY_TOKEN` | قناة إشعارات ntfy (الافتراضي `71wm-alkindi-uae`) |
| `ALEXA_TOKEN` / `ALEXA_DEVICE` / `ALEXA_DEVICE_2` | إعلان صوتي عبر VoiceMonkey |

> ملاحظة: قناة ntfy العامة يستطيع أي شخص يعرف اسمها قراءتها أو النشر فيها. يُنصح باسم غير متوقَّع عبر `NTFY_TOPIC` أو حماية القناة بـ `NTFY_TOKEN`.

## التنبيهات بالبريد

`auto_alert.py` يفحص 15 محطة، ويرسل بريداً فقط إذا تجاوزت إحدى العتبات خلال 18 ساعة:

- عاصفة ≥ 65٪
- رذاذ الكوس ≥ 60٪
- ضباب ≥ 50٪

كل نوع يُرسل مرة واحدة في اليوم (توقيت الإمارات)، ويُحفظ ذلك في `alert_state.json` الذي يُخزَّن بين التشغيلات عبر `actions/cache`. إذا فشل إرسال نوع واحد تُرسل بقية الأنواع ويُعاد المحاولة للنوع الفاشل في التشغيل التالي فقط.

### GitHub Actions

1. في المستودع: Settings → Secrets and variables → Actions
2. أضف:
   - `SENDER_EMAIL` بريد Gmail المُرسِل
   - `APP_PASSWORD` كلمة مرور التطبيقات من Google (16 حرفاً، ليست كلمة الحساب)
   - `ALERT_RECIPIENTS` المستلمون مفصولون بفاصلة (يُفضَّل على `email_list.txt` حتى لا تظهر العناوين علناً في المستودع)
   - `OPEN_METEO_API_KEY` (اختياري)
3. الملف `.github/workflows/auto_alert.yml` يعمل **كل ساعة**، ويمكن تشغيله يدوياً من تبويب Actions.

التشغيل اليدوي المحلي:

```powershell
$env:SENDER_EMAIL="you@gmail.com"
$env:APP_PASSWORD="xxxx xxxx xxxx xxxx"
$env:ALERT_RECIPIENTS="a@example.com,b@example.com"
python auto_alert.py
```

## الملفات

- `app.py` — التطبيق
- `auto_alert.py` — التنبيه المجدول بالبريد
- `check_alerts.py` — إيقاظ نسخة Render دورياً
- `style.css` — تنسيقات إضافية
- `Meta_data34.csv` — بيانات المحطات
- `climate_yearly_almanac_till_dec_20252.csv` — السجل المناخي اليومي
- `imagine_images/` — صور الظواهر الجوية
- `.github/workflows/auto_alert.yml` — الجدولة
