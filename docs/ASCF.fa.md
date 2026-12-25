# اجرای محلی نگاشت ASCF، مرحلهٔ اول

این راهنما برای ابزار خط فرمان موجود است، نه نصب Studio یا MCP. [مهارت موجود](../skills/scf-mapping-translation/SKILL.md)، [قواعد](../skills/scf-mapping-translation/references/workflow.md) و [قرارداد داده](../skills/scf-mapping-translation/references/data-contract.md) را پیش از ثبت تصمیم بخوانید. مهارت سازنده را تغییر ندهید. آستانهٔ حالت پیش‌فرض همچنان ۵ تا ۱۰ است. افزونهٔ ASCF فقط با انتخاب صریح فعال می‌شود.

## ۱. محیط و ورودی‌های خصوصی

از ریشهٔ مخزن، در Bash با Python نسخهٔ ۳٫۱۱ یا بالاتر اجرا کنید. در ویندوز نیز می‌توانید به جای فعال‌سازی، مفسر محیط مجازی را مستقیم اجرا کنید.

~~~bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -q
python scripts/audit_release.py
mkdir -p local-data
run() { python skills/scf-mapping-translation/scripts/run.py "$@"; }
~~~

نام‌های زیر مسیر پیشنهادی فایل‌های مجاز شما هستند، نه فایل‌های همراه پروژه. برای آزمون واقعی، بسته و مهارت اصلی Core و نسخهٔ روش نگاشت را بررسی کنید. بدون منابع معتبر توقف کنید؛ دادهٔ مصنوعی جایگزین نیست. فایل‌ها را به سرویس بیرونی نفرستید. نیازی به کلید یا API نیست.

- فایل انگلیسی en.xlsx: برگه‌های SCF 2026.4 و Assessment Objectives 2026.4 و شناسه، شرح و هدف ارزیابی هر کنترل. فقط انگلیسی سند تصمیم است.
- فایل فارسی fa.xlsx: برگهٔ SCF 2026.4 با سرستون‌های SCF #، SCF Control و Control Description در ۲۰ ردیف نخست. شناسه‌ها دقیقاً مطابق انگلیسی، یکتا و شامل تمام کنترل‌های انتخاب‌شده باشند. عنوان و شرح عین فایل فارسی است؛ شرح باید متن فارسی باشد.
- فایل reference.xlsx: یک برگهٔ STRM Mapping با ده ستون [قرارداد داده](../skills/scf-mapping-translation/references/data-contract.md) به همان ترتیب از ردیف اول. قالب سادهٔ بدون ادغام، جدول اکسل، ردیف یا ستون مخفی و قالب‌بندی شرطی لازم است. قالب عددی General، @ یا 0 باشد. سبک سلول‌ها، ارتفاع ردیف‌ها، عرض ستون‌ها، جهت صفحه، خطوط شبکه و ثابت‌کردن سطرها بررسی می‌شوند. برای ردیف‌های اضافی، سبک آخرین ردیف داده تکرار می‌شود. محتوای نمونه منتقل نمی‌شود. اگر چیدمان واقعی متفاوت است آن را دست‌کاری نکنید؛ پیش از پایلوت سازگاری را بررسی کنید.
- اصل سند و inventory.json: شناسه، نام و متن کامل بند، پیش‌گفتار و صفحات فیزیکی را از اصل استخراج و مقابله کنید. هش سند را با فایل واقعی تطبیق دهید. نمونهٔ ساختار در [فهرست مصنوعی](../examples/synthetic/inventory.json) است. پایلوت پس از موفقیت آزمون‌ها، فقط Core و حداکثر ۲۰ بند اصلی؛ نگاشت انبوه و Advanced مجاز نیست.

~~~bash
run import-scf --xlsx local-data/en.xlsx --scf-version 2026.4 --out local-data/catalog.json
sha256sum local-data/{en.xlsx,catalog.json,inventory.json,fa.xlsx,reference.xlsx}
run shortlist --catalog local-data/catalog.json --query "عبارت جست‌وجوی تکلیف"
~~~

## ۲. وظیفهٔ ایجنت و دفتر تصمیم

[دفتر مصنوعی](../examples/synthetic/ledger.json) فقط نمونهٔ ساختار پایه است؛ شناسه‌ها، امضا، زمان، نمره یا تأیید آن را کپی نکنید. برای هر بسته، آرایه‌های قرارداد را کامل کنید. در metadata مقدار scf_version را برابر رشتهٔ 2026.4 و catalog_sha256 و inventory_sha256 را برابر هش فایل‌های کامل قرار دهید. برای ASCF، در کنار فیلدهای پایه، این موارد لازم است:

| مسیر | مقدار و کاربرد |
|---|---|
| metadata.profile.extension | رشتهٔ دقیق ASCF؛ برای حالت پیش‌فرض این کلید را حذف کنید |
| metadata.persian_sha256 و metadata.template_sha256 | هش فایل فارسی و قالب مرجع |
| metadata.display_review | بازبینی واقعی تطبیق نسخه، شناسه و ترجمه، با ساختار review |
| mappings[].decision_reason | دلیل فارسی انتخاب، مبتنی بر شاهد انگلیسی |
| mappings[].weak_reason | برای امتیاز صحیح ۱ تا ۴، توضیح فارسی دربارهٔ محدودیت و دلیل حفظ رابطه |
| coverage_reviews[].minimality_reason | توضیح ضرورت هر کنترل و پیامد حذف آن |
| coverage_reviews[].residual_clauses | بندهای پوشش‌نیافته به فارسی؛ فقط اگر شکافی نیست آرایهٔ خالی |
| no_matches[].reason | دلیل فارسی نبود رابطه؛ بدون کنترل، مبنا یا امتیاز، حتی صفر |

۱. هر تکلیف مستقل را با زمینهٔ ارثی، مسئول، عمل، دامنه، زمان و قیدها استخراج کنید؛ شناسه و متن والد را عوض نکنید. خروجی برای هر زوج تکلیف و کنترل یک ردیف با متن کامل والد دارد. شناسهٔ تکلیف و صفحه در یادداشت است.

۲. مدل باید فراتر از رتبه‌بندی واژگانی، همهٔ کنترل‌های مرتبط و AOهای انگلیسی را بررسی کند. برای هر گزینهٔ رقیب، تصمیم و دلیل در search_reviews ثبت شود. شناسهٔ مالک AO از ستون مرجع می‌آید نه پیشوند. کمترین مجموعهٔ کافی را بر اساس سهم واقعی هر کنترل انتخاب کنید؛ صرف شباهت موضوع کافی نیست.

۳. جهت رابطه از تکلیف به کنترل است. برابری یعنی دو شمول؛ در Subset Of فقط سمت کنترل و در Superset Of فقط سمت تکلیف دامنهٔ اضافی دارد. برای برابری و زیرمجموعه، مثال نقض را بررسی کنید. Intersects With فقط با جزء الزامی مشترک و تفاوت در هر دو سمت مجاز است. شاهد دقیق، دلیل مستقل امتیاز و بازبینی معنایی را ثبت کنید. رتبه یا وزن کنترل نمره نیست. برای یک رابطهٔ ناقص، شکاف غیرخالی لازم است؛ برای چند کنترل، پوشش مشترک را بررسی کنید.

۴. pending باید خالی باشد. فقط تکالیف کامل یک یا چند بند متوالی را در batch.json قرار دهید. هش و فراداده در تمام بسته‌ها یکسان باشد. تأیید مدل را انسانی معرفی نکنید. اعتبارسنجی ساختاری صحت حقوقی، کامل بودن جست‌وجو یا کیفیت ترجمه را اثبات نمی‌کند.

## ۳. ثبت، ادامه و خروجی

~~~bash
inputs=(--catalog local-data/catalog.json --inventory local-data/inventory.json --persian-xlsx local-data/fa.xlsx)
state=local-data/progress.json
run checkpoint "${inputs[@]}" --state "$state" --template local-data/reference.xlsx
run checkpoint "${inputs[@]}" --state "$state" --template local-data/reference.xlsx --ledger local-data/batch.json
run checkpoint "${inputs[@]}" --state "$state" --template local-data/reference.xlsx
~~~

اولین دستور بدون دفتر، شناسهٔ بند بعدی را می‌دهد. دستور دوم فقط بستهٔ **جدید** را اضافه می‌کند. پس از توقف، دستور سوم را اجرا کنید: وضعیت قبلی دوباره اعتبارسنجی می‌شود و next نقطهٔ ادامه را نشان می‌دهد. هم‌زمان فقط یک نویسنده مجاز است. بستهٔ نامعتبر جای وضعیت سالم را نمی‌گیرد. با تغییر منابع، وضعیت جداگانه بسازید. برای حالت پایه، گزینهٔ فایل فارسی را حذف کنید. برای خروجی نهایی باید وضعیت COMPLETE باشد.

~~~bash
run validate "${inputs[@]}" --ledger "$state" --report local-data/validation.json
run build-xlsx "${inputs[@]}" --ledger "$state" --template local-data/reference.xlsx --out local-data/result.xlsx
run check-xlsx "${inputs[@]}" --ledger "$state" --template local-data/reference.xlsx --xlsx local-data/result.xlsx
~~~

فقط SAVED_XLSX_VERIFIED نشان می‌دهد نسخهٔ ذخیره‌شده با ردیف‌های محاسبه‌شده سازگار است. پیش از انتشار، تطابق ظاهری با مرجع، متن و شواهد را جداگانه بازبینی کنید. هیچ ورودی، وضعیت یا خروجی خصوصی را به مخزن عمومی اضافه نکنید.
