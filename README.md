# GameLoc Studio

ابزار یکپارچه‌ی فارسی‌سازی بازی‌های Unity (روی dumpهای JSON برنامه‌ی UABEA).

## نصب و اجرا
    pip install -r requirements.txt
    python run.py

## روند کار
1. **Project** — پوشه‌ی dumpها، پوشه‌ی خروجی، فایل ترجمه و *پروفایل* را انتخاب کن، بعد «Scan».
2. **Translate** — ترجمه‌ی ساده‌ی فارسی را بنویس (بدون هیچ تبدیلی). برای هوش مصنوعی:
   «Copy AI batch» ← جواب را بگیر ← «Paste AI result…». ردیف‌های ⚠ تگ یا placeholder گم‌شده دارند.
3. **Build** — dumpهای ترجمه‌شده در پوشه‌ی خروجی ساخته می‌شوند (فایل‌های اصلی دست نمی‌خورند).
   بعد در UABEA با Import Dump برگردان و asset را ذخیره کن.
- **Search & edit** — جست‌وجوی هر متن در dumpها و ویرایش مستقیم (نسخه‌ی .bak ساخته می‌شود).
- **Game plugin** — پلاگین BepInEx (فونت و راست‌به‌چپ) و فایل build_plugin.bat را در پوشه‌ی بازی می‌سازد.
  فونت دلخواه (.ttf/.otf) را همان‌جا انتخاب کن: کپی می‌شود و در `BepInEx/config/ir.test.persianfont.cfg` ثبت می‌شود (بدون ساخت دوباره).
  تراز متن‌های فارسی به‌طور پیش‌فرض فقط برای متن‌های بلندتر از ۳۰ نویسه یا چندخطی راست‌چین می‌شود؛
  مقدار آستانه در تب **Game plugin** قابل تغییر است. برای هر شیء می‌توان مسیر کامل سلسله‌مراتب Unity را
  در `Keep existing alignment`، `Force right` یا `Force left` گذاشت (هر مسیر در یک خط؛ مثلاً
  `PauseMenu/Back/Label`). `Log full paths` خود متن فارسی و مسیر آن را در لاگ BepInEx می‌نویسد.
  تنظیم‌ها در بخش `[Alignment]` فایل پیکربندی ذخیره می‌شوند و برای اعمال تغییرات باید بازی را دوباره اجرا کرد.

## پروفایل‌ها (انعطاف‌پذیری)
هر بازی با یک فایل JSON توصیف می‌شود (`gameloc/profiles/` یا `~/.gameloc/profiles/`):
- `kind: "field"` همه‌ی متن‌های یک فیلد (مثلاً `m_text`)، کلید = خود متن.
- `kind: "table"` جدول رکوردها (مثل SpeechManager): `array_path`, `id_key`, `source_key`,
  `target_path` + `target_index` (کدام زبان جایگزین شود)، `skip_types` (مثلاً کلیدواژه‌ها).
- حالت نمایش: `tmp` (TextMeshPro با RTL)، `visual` (بقیه‌ی سیستم‌ها، با شکستن خط خودکار)،
  `raw`. با `default_mode`، `mode_by_type` و `mode_by_id` برای هر متن تعیین می‌شود.
- در پنجره‌ی «View / edit profile» می‌شود پروفایل جدید ساخت.

## ساختار
    gameloc/core   منطق بدون رابط (rtl, extractors, store, ai, search, buildplugin) + تست
    gameloc/gui    رابط PySide6
    tests          python -m pytest tests  |  python tests/smoke_gui.py
