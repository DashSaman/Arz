# بازبینی آفلاین حساب و منبع داده | ۲۰۲۶-۱۲-۳۰

**تصمیم مالی منفی است. سرمایهٔ مجاز صفر و اجرا غیرفعال است.** هدف روزانه و تعداد معامله سناریوی پژوهش‌اند. هیچ نامزدی شرایط آزمون کاغذی را ندارد. تغییرها در تشخیص آفلاین است. ثبت اولیه و زمان اولین مشاهده حفظ می‌شود. تغییر زمان اجرا، راهبرد یا تنظیمات به بازبینی فنی و شناسهٔ تازه پیش از آزمون نیاز دارد.

مبنای بررسی `ed7086ae3cf4318ed1e71c4807b368806d09da31` پس از ادغام #111 و نسخهٔ کد `4e3de5ace5406ddaac891438713295cd40cf877a` است. وضعیت، آزمون و امنیت اکتبر قدیمی‌تر از شواهد دسامبرند. فایل کنترل اکتبر سازگاری داخلی را می‌سنجد. در GitHub هنوز #100 و #15 و #17 و #18 پیش‌نویس باز بودند. [اجرای 52627112975](https://github.com/DashSaman/Arz/actions/runs/52627112975) موفق بود و مراحل دریافت و افزودن مشاهده رد شدند.

## پیگیری ۳۰ دسامبر، نقشهٔ شکاف و تطبیق رسید

**زمان مشاهدهٔ ۲۵۳ بازه هنوز مفقود است.** از ۲۷۶ فایل Base تعداد ۱۸۲ بازهٔ چهارساعتهٔ متمایز و ۹۴ درخواست تکراری به دست آمد. از ۲۷ اکتبر ساعت صفر تا پیش از ۲۹ دسامبر ساعت صفر UTC، شبکه ۳۷۸ بازه دارد. از ۱۲۵ جفت کامل، ۴۳ جفت طی یک ساعت ثبت شدند. برای ۱۹۶ بازه سند دریافت نگهداری نشده و ۵۷ بازه درخواست بدون جفت کامل دارند. از این ۵۷ بازه، در ۵۱ مورد فقط فقدان مبهم، در پنج مورد فقط HTTP 500 و در یک مورد تک‌دارایی همراه با وقفهٔ دارایی دیگر دیده شد. ۱۶ پیام HTTP 500 شامل هر دو دارایی و تلاش‌های تکراری است.

مقایسهٔ قبلی تا ۳۷۱ بازه و ۲۴۶ شکاف پیش رفته بود. گزارش تاریخیِ مقید به هش یک بازهٔ دیگر را هم پوشش می‌دهد، بنابراین **۲۴۷ شکاف** در پنجرهٔ آن قرار دارند. پایان انحصاری منبع تاریخی ساعت صفر ۲۸ دسامبر UTC است. شش بازهٔ خارج از آن در همان روز قرار دارند. برای پنج مورد فایل و برای آخرین مورد محتوای پاسخ وجود ندارد. فرمان پوشش ۱۶۱ قطعهٔ زمانی با انتهای انحصاری تولید می‌کند. با تغییر علت یا عبور از مرز گزارش، قطعهٔ جدید می‌سازد. کندلی ثبت نمی‌کند و زنجیرهٔ پنج‌تایی و شمار روز معتبر ثابت می‌ماند. اختلاف دو منبع در بعضی نقاط حدی از ۵٪ بیشتر است. بازیابی قیمت تاریخی هم زمان مشاهدهٔ اصلی را برنمی‌گرداند.

**دامنهٔ جست‌وجو.** هر دو نسخهٔ محلی، ۱۱۶۸ کامیت قابل دسترس از شاخه‌ها و مراجع محلی نسخهٔ پژوهش، ۲۶۶۴ محتوای یکتای گیت، ۴۲ عضو ZIP و ۲۰ جریان gzip بررسی شد. ۲۷۶ نام فایل متمایز در آرشیو ثبت مشاهده پیدا شد. از یازده هش مورد انتظار شامل دو CSV، مشخصات بازپخش، چهار صفحه و چهار فراداده فقط مشخصات بازپخش منطبق بود. هش ممیزی و مقایسه جداگانه بررسی شد. فایل قیمت بومی و CSV آرشیو پیشین پیدا نشدند. بررسی هدفمند دادهٔ پروژه و محل‌های محلی خروجی مورد منطبق نداشت. پیمایش گسترده‌تر پوشه‌های ویندوز پیش از تکمیل متوقف شد. گزارش ذخیره‌شدهٔ CI قبلاً ۱۱۰۰ مورد فایل منبع و ممیزی را در دو آرشیو تطبیق داده بود. در پنج اجرای زمان‌بندی‌شدهٔ بررسی‌شده در نسخهٔ مبنا دریافت داده رد شد. پوشش کامل آرشیوهای راه‌دور و پایش مستمر اثبات نشده است.

**اسپات Toobit.** بررسی ذخیره‌شده صفر سابقهٔ حساب و صفر خروجی بازار را ثبت کرده است. نمونهٔ تسویه مصنوعی است. صورت‌حساب اجرا و رسید تلاش‌ها برای تأیید کارمزد واقعی، رد، لغو جزئی، تأخیر، انتقال و برداشت پیدا نشد. محاسبه اکنون استفادهٔ دوباره از یک رسید مثبت را حتی بین دو چرخه رد می‌کند. هش کل رسید ردیف‌های هزینه را متمایز نمی‌کند. قبلاً هزینهٔ تکراری ۰٫۰۲ با ماندهٔ پایانی دست‌کاری‌شده تطبیق می‌خورد. دو آزمون خطا را بازتولید کردند. با رسید مستقل دوم تطبیق موفق شد. مقدار کارمزد در ارز پایه و مظنه اکنون جداگانه در خروجی می‌آید. در نمونهٔ اجرای چندمرحله‌ای، ۰٫۰۰۱ BTC و ۰٫۱۳ USDT کارمزد پرداخت شد و هزینهٔ اجرا همراه کارمزد همان ۰٫۳۹ USDT ماند. هزینهٔ مفقود و سود واقعی پس از همهٔ هزینه‌ها نامعلوم است.

پنج حالت ذخیره‌شدهٔ دفتر سفارش مصنوعی ETHUSDT دقیقاً بازتولید شد. برای موجودی اولیهٔ ۲۰ USDT با فرض کارمزد گیرنده از ارز مظنه، تغییر وجه نقد منفی ۰٫۰۷ و با کارمزد دوبرابر منفی ۰٫۱۱ بود. در فرض کارمزد خرید از ارز پایه، تغییر وجه نقد منفی ۲٫۰۵ همراه با ۰٫۰۰۰۹۹۱ ETH فروش‌نرفته بود. تفسیر این اختلاف نقدی به‌عنوان زیان اجرا ارزش موجودی را حذف می‌کند. این نمونه‌ها هزینهٔ واقعی، رشد حساب و عملکرد کاغذی را تأیید نمی‌کنند.

فرمان‌های زیر روی نسخهٔ LF اجرا می‌شوند. بازیابی تاریخی مستلزم تطبیق هش فایل‌های محلی با ورودی‌های ثبت‌شدهٔ مقایسه است. ثبت و پروتکل موجود حفظ شوند. آزمایش جدید به بررسی فنی و شناسهٔ مستقل نیاز دارد. در اوبونتو کنترل، بازپخش، ۱۲۳ آزمون هدفمند و مجموعهٔ کامل کد خروج صفر داشتند. ۲۲۵۲ موفق، صفر شکست و چهار مورد کنارگذاشته‌شده به‌علت همان وابستگی‌های موتور پژوهشی ثبت شد. تصمیم مالی منفی، سرمایه صفر و اجرا غیرفعال است.

### 2026-12-30 · e6ae7eed65e54b83f2a6435fe49db393922380a9

[Coverage](../../scripts/strat01_retained_archive_coverage.py) · [Pinned comparison](../../reports/strat01/2026-12-28-native-dex-recovery/native_provider_crosscheck.json) · [Spot diagnostic](../../scripts/strat01_spot_settlement_cost_intake.py)

| SHA-256 | Input |
| --- | --- |
| `4b94cdd3dad8aa562d470def667d9c85240a6ff1962187b21a5ceaada6d418a2` | forward manifest |
| `cc4b4c9c37f166e4fc03820f8083aad53bd833144845d580179c67e3938c1060` | native provider comparison |
| `b68d87a301962a58574bfe771fd21099419d33a45879d3fc22d1b1444c2d7058` | native 4h audit |
| `72e5d09e405d396f5da1b87fdb61c99362efe09f5df8713c0a5794fcf3480dc9` | native replay manifest |
| `ec45f27bd76f4d9f0ed24f420bcbbf1f5810e46ee16173d23be3876e8bbbf88e` | ETHUSDT synthetic book |
| `825ab1991883e21910eff5f2dbfa94cc37c914ee59fb5cdb8e143d7fc463af39` | gaps.json (LF) |

```bash
python3 scripts/strat01_retained_archive_coverage.py --gap-inventory > gaps.json
python3 -m unittest tests.test_strat01_retained_archive_coverage tests.test_strat01_spot_settlement_cost_intake tests.test_toobit_spot_evidence -q
```

```python
from pathlib import Path
import json
import sys
sys.path.insert(0,'src')
from arz import toobit_spot_evidence as v
d=Path('reports/toobit-spot/2026-12-28')
r=v.assess(v.strict_json((d/'synthetic-book-evidence.json').read_text(encoding='utf8')))
a=json.loads((d/'synthetic-book-result.json').read_bytes())
assert a == r and r['actual_total_cost_quote'] is None and r['actual_net_pnl_quote'] is None

for scenario in r['scenarios']:
    print(scenario['name'], scenario['hypothetical_quote_cash_delta_after_modeled_commissions_not_all_costs']['fraction'],
          scenario['remaining_base_dust_unvalued']['fraction'])
```


## مانع S0

گردآورنده آخرین بازهٔ بستهٔ چهارساعته بر حسب ثانیهٔ UTC را تا یک ثانیه پیش از انتهای آن درخواست می‌کند. در Base جفت‌های WETH/USDC و cbBTC/USDC به‌ترتیب شناسهٔ موقت 4564367 و 4705508 دارند. هویت به بررسی زنجیره، کارمزد، استخر و ترتیب توکن وابسته است. آخرین درخواست از ساعت ۲۰ روز ۲۸ دسامبر تا نیمه‌شب UTC بود. هش بدنهٔ خالی 11017 و 11018 ثانیه پس از بسته‌شدن ثبت شد. علت می‌تواند نامعلوم بماند. بی‌معامله بودن بازار یا قطع منبع اثبات نشده است.

[منبع](../../reports/strat01/forward/20261229T030337Z.json)، [ممیزی](../../reports/strat01/audits/20261229T030337Z.json) و [رخداد](../../reports/strat01/prospective-shadow-source-only-v1/events/1798488000.json) هم‌خوان‌اند. از ۲۷۶ فایل معتبر و ۱۸۲ بازهٔ درخواستی متمایز، ۱۲۵ بازه کامل بود. ۴۳ مورد در ساعت اول و ۸۲ مورد دیرتر ثبت شد. اختلاف نسخه صفر و بلندترین رشتهٔ کامل و به‌موقع هر دو ۵ از ۱۹۴ بود. شاخص یک‌ساعته انتشار در لحظهٔ بسته‌شدن را ثابت نمی‌کند. اولین بازهٔ مستقل ۲۷ اکتبر ساعت صفر UTC مفقود است. زمان نخستین دریافت آن با دادهٔ بعدی قابل بازیابی نیست.

برای هر دارایی ۸۸ پاسخ خالی ثبت شده و در مجموع ۱۶ خطای HTTP 500 و یک timeout وجود دارد. خطای انتقال و تجزیه در حالت ناموجود می‌ماند. محدودیت‌هایی مانند 429 مشمول توقف قبلی‌اند. ممیزی آفلاین ناسازگاری جفت، زمان بازه، ترتیب مشاهده، هش، محتوای کندل و ادعای اجرای معامله را رد می‌کند. هش غیرخالیِ بدون ردیف جدا شمرده می‌شود. شمارش آرشیو ثابت ماند. جمع‌آوری، کد مقید به هش، زمان‌بندی و دفتر ثبت دست‌نخورده‌اند.

## مسیر حساب

| مسیر | شاهد و محدودیت |
| --- | --- |
| تشخیص Base | `strat01_base_identity_forward` ← دریافت بازهٔ بسته، سپس `strat01_investment_readiness` برای زمان و پوشش دو دارایی و `strat01_collector_health_reconciliation` برای ممیزی. درخواست‌های ناقص جدا می‌مانند. مظنهٔ یک بلوک و تخمین گس بر اساس اندازه، هزینهٔ شکست و اجرای با تأخیر را مشخص نمی‌کنند. |
| شبیه‌سازی تاریخی | `src/arz/data.py` کندل را اعتبارسنجی می‌کند. `Strategy.signal` پس از بسته‌شدن هدف می‌سازد. `Engine.step` از بازشدن بعدی، حجم قبلی، لغزش، کارمزد و گس فرضی استفاده می‌کند. `Risk.check/update` توقف را کنترل می‌کند. `Portfolio.buy/sell/failed_attempt` وجه نقد، بهای تمام‌شده و موجودی را ثبت و `metrics.summarize` موقعیت باز را ارزش‌گذاری می‌کند. شواهد در `tests/test_engine.py` و `reports/backtests` است. |
| اسپات | `src/arz/spot_book_model.py` عمق فرضی را طی می‌کند. `strat01_spot_settlement_cost_intake.py` زمان سیگنال به‌علاوهٔ ۶۰ ثانیه، ارسال در ۳۰ ثانیه و ترتیب اجراها را می‌سنجد. در نمونهٔ مصنوعی خرید چندمرحله‌ای ۰٫۰۹۹ BTC تحویل می‌دهد. اعتبار ۱۰٫۷۹ منهای بدهی ۱۰٫۱۹ برابر ۰٫۶۰ USDT است. سود مرجع ۰٫۹۹ منهای ۰٫۳۹ اسپرد، انحراف و کارمزد نیز همین است. پس از هزینهٔ معلوم ۰٫۵۸ می‌ماند. برداشت نامعلوم و تلاش‌های ثبت‌نشده سود کامل را نامعلوم می‌گذارند. اجرای خالی، موجودی باز و شناسهٔ تکراری چرخه نمی‌سازند. لغو و جامعیت سوابق به مدارک خصوصی معتبر نیاز دارند. قیمت Coinbase و گس Base به Toobit منتقل نمی‌شوند. |
| بازپخش | `paper.paper_step` قفل، ذخیرهٔ اتمی، زمان و وضعیت را می‌سنجد. `strat01_prospective_shadow_ledger.py` ثبت، منبع، ممیزی و زنجیرهٔ رخداد را تأیید کرد. یک مشاهده، پنج فاصلهٔ ثبت‌نشده، صفر اجرا، صفر روز معتبر و سود نامعلوم. آزمون‌ها تکرار، ترتیب، وقفه، کهنگی و دست‌کاری را می‌پوشانند. |

## محاسبهٔ مالی ثابت

سه خانوادهٔ روند، مومنتوم و بازگشت به میانگین در هشت سناریو با ۹۹۹ کندل چهارساعته بررسی شدند. [مشخصات](../../reports/backtests/manifest.json)، [خلاصه](../../reports/backtests/summary.csv) و [معیارها](../../reports/backtests/benchmarks.csv) در دسترس‌اند. [فهرست اکتبر](../../reports/strat01/2026-10-31-all-strategies/registry.csv) شامل ۱۶۴ ردیف در ۳۲ عنوان از جمله کنترل‌ها و موارد مسدود است. S0 شکست ۱۲۰ کندلی و خروج ATR دارد. H1 اجماع کیف پول، H2 تأیید روند با جریان کیف پول، H3 اسکالپ و H4 چرخش رهبران را می‌سنجد. مطالعات بعدی پروتکل مستقل دارند. دورهٔ بکر تازه‌ای برای این مقایسه باقی نمانده است.

دفتر ارزش حساب و معاملات بستهٔ بازگشت به میانگین دوباره محاسبه شد. تولید سیگنال از ابتدا به دادهٔ خام غایب نیاز دارد. بازده کل، افت و ضریب سود به ۲۰۰ ارزش‌گذاری و چهار چرخه مربوط‌اند. رشد و شارپ توصیفی بر اساس ۳۳ روز کامل UTC شامل روزهای بی‌معامله، نرخ بدون ریسک صفر و انحراف معیار نمونه با ضریب رادیکال ۳۶۵ هستند. دو روز ناقص مرزی اختلاف شارپ قبلی با ۳۴ سبد زمانی را توضیح می‌دهند. محاسبهٔ مرکب اکنون روز مفقود را رد می‌کند. بازده وجه نقد صفر و نگهداری ۲۰ دلار با موجودی باز به‌ترتیب منفی ۰٫۴۰۵٪ و ۰٫۴۴۴٪ بود.

| هزینه | کل | هندسی روزانه | افت | ضریب سود | شارپ | کران پایین اصلاح‌شدهٔ روزانه |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| پایه | +0.14273% | +0.004789% | 1.4295% | 1.1802 | 0.3572 | −0.09057% |
| دوبرابر | −0.17770% | −0.003711% | 1.5941% | 0.8130 | −0.2346 | −0.09609% |

از ۹ مقایسهٔ بازنمونه‌گیری دوری هفت‌روزه هیچ موردی قبول نشد. محاسبهٔ مستقل با ترکیب بازده خالص روزها و تطبیق سود معاملات با وجه نقد انجام شد. [پژوهش #111](../../docs/fa/strat01_primary_daily_disagreement_20261229.md) از ۵۵۵ سیگنال، ۸۴ هم‌پوشانی را کنار گذاشت و ۴۷۱ رخداد را سنجید. حساب پیوسته طی ۳۰۵۹ روز فقط ۲۰، ۱۹ و ۱۸ چرخه بست و به‌ترتیب ۵٫۸۴۵۵٪، ۷٫۰۰۴۲٪ و ۸٫۸۵۱۵٪ زیان داد. وجه نقد صفر و نگهداری ۲۰ دلار BTC و ETH در هزینهٔ میانی ۱۳۴٫۶۴۳٪ و ۷۹٫۷۲۹٪ بازده داشتند. بازسازی کف هزینه تا خطای گرد کردن منطبق بود. در هزینهٔ میانی و سنگین، خروج زمان‌بندی‌شده نسبت به خروج زودتر ناشی از قفل ریسک به‌ترتیب ‎−۰٫۳۹۳۴۹ و ‎+۰٫۰۵۰۵۹ دلار اختلاف دارد. قیمت‌گذاری مجدد به ورودی شش‌ساعتهٔ مجاز با هش‌های `input_pins` وابسته است. همهٔ ۵۴ کران اصلاح‌شده منفی بود. فرضیه رد می‌ماند.

## شرایط و ادامه

حداقل ۹۰ روز آینده‌نگر، ۱۰۰ معاملهٔ بسته، ضریب سود ۱٫۵، افت حداکثر ۱۰٪ و کران پایین اصلاح‌شدهٔ مثبت در حالت پایه و فشار حفظ می‌شوند. [پروتکل تاریخی](../../reports/strat01/2026-10-31-all-strategies/other/historical_gates.json) برای H3 شش ماه، ۲۰۰ چرخه با ۵۰ مورد در هر جفت، هزینهٔ دقیق، ۹۰ روز و ۱۰۰ چرخهٔ آینده‌نگر و ضریب ۱٫۸ برای استثنای نرخ برد پایین را می‌خواهد. H4 سه سال، ۳۶ چرخه یا چرخش، سه رژیم، فهرست در دسترس در هر تاریخ و ۱۸۰ روز و ۱۲ چرخهٔ آینده‌نگر می‌خواهد. کف عمومی در بررسی مستقل حفظ می‌شود. گذشت ۹۰ روز و ۱۹۴ جفت به‌موقع دو شرط مجزا هستند.

گام بعدی اثبات مستقل دسترسی مجاز به منبع و تهیهٔ شواهد قیمت قابل اجرا با تأخیر و همهٔ هزینه‌های تلاش برای همان بازار است. پیش از نتیجهٔ تازه، بازار، تصمیم، اجرای با تأخیر، قواعد ریسک و رد، پنجره‌های غلتان، دورهٔ آیندهٔ دست‌نخورده، نقد و نگهداری، فشار هزینه و اصلاح آزمون‌های متعدد ثبت شوند. بررسی فنی و شناسهٔ جدید لازم است. مجوز مالی جداست.

## بازتولید

در نسخهٔ LF از درخت گیت `6387284b6c9541042f961086060abbc5bdb21c08` برای reports/strat01/forward، فرمان‌های لینوکس را از ریشه و سپس قطعهٔ پایتون را در همان محیط اجرا کنید. نتیجه در خروجی استاندارد است. کنترل پیش و پس، نمونه، دفتر، ۱۱۶ آزمون هدفمند، مجموعهٔ کامل و محاسبات کد خروج صفر داشتند. در لینوکس پیش از تغییر ۲۲۴۱ و پس از تغییر ۲۲۴۵ آزمون موفق و در هر دو صفر شکست و چهار مورد کنارگذاشته‌شده به‌علت نیاز به موتور پژوهشی قفل‌شده بود. در ویندوز پیش از تغییر ۱۵۱ خطا به‌علت امکانات POSIX، پیوند نمادین، fcntl و مسیر /tmp ثبت شد. آزمون‌های بدنهٔ مفقود ابتدا ۹ شکست و آزمون فاصلهٔ تقویمی یک شکست داشتند. پس از اصلاح همه گذشتند.

### SHA-256

| Input | SHA-256 |
| --- | --- |
| reports/strat01/forward/20261229T030337Z.json | `c230381ada86875178572cca43e9342640f4d08607a5fa97b490317a5c7d44c5` |
| reports/strat01/prospective-shadow-source-only-v1/events/1798488000.json | `b6c1d25117455ff46fe794a44d637ba28ece784c9a37c65aaa9c0cf4729c605e` |
| configs/research.json | `8cfb8c9549c1be7a84e6fc282c14af7c02d6ea21986d5f1b5faeb750ac548fb4` |
| Base 4h OHLCV (manifest) | `283346087387fac0d312971e8c408c16d184212efe1458e06b692d0daf351e30` |
| final_holdout_mean_reversion_equity.csv | `4126e8caf07b88af114b2e4a62caa4da9b41a8d97c9180dad499dd904fa88ed6` |
| holdout_double_cost_mean_reversion_equity.csv | `695c49680746505ef0cc94aae5d31d62976a921065c8af50c2df79ccd47fef82` |
| reports/strat01/2026-12-29-primary-daily-disagreement/all_attempts.json | `5f4c3e8fc52df4451e20dade81e5f3d05f0889c57d3cd23c2997b5c6b185f34b` |
| PR111 protocol | `af092e687257c261fafd3f700bb952c53b4be34f81e7a8745151a76f31e6c92d` |

```bash
export PYTHONPATH=src:.
python3 scripts/verify_research_control.py
python3 scripts/compound_audit.py --csv data/SYNTHETIC_example_daily_returns.csv --initial 100
python3 -m scripts.strat01_prospective_shadow_ledger verify --root reports/strat01/prospective-shadow-source-only-v1 --source-dir reports/strat01/forward --audit-dir reports/strat01/audits
python3 -m unittest tests.test_strat01_spot_settlement_cost_intake tests.test_strat01_collector_health_reconciliation tests.test_compound_audit tests.test_strat01_primary_daily_disagreement tests.test_engine tests.test_strat01_prospective_shadow_ledger tests.test_strat01_paper_runtime tests.test_toobit_spot_evidence -q
python3 -m unittest discover -s tests -v
```

```python
from pathlib import Path
import math, statistics, json
from scripts import strat01_geometric_robustness as g
from scripts import strat01_primary_daily_disagreement as p
from scripts import compound_audit as ca
from datetime import date, timedelta
from scripts import strat01_collector_health_reconciliation as h
d=h.source.FORWARD
x=h.source.audit_capture_dir(d)
print(len(x['source_manifest']), len(x['complete_both_asset_bar_starts']),len(x['operationally_timely_both_market_bar_starts']),x['max_consecutive_complete_both_asset_bars'])
c=h._counter()
for f in sorted(d.glob('*.json')):
    doc=h.strict(f.read_bytes())
    h._update(c,doc,h.source.snapshot_summary(doc,filename=f.name))
print(h._public(c)['candles'],h._public(c)['candle_errors'])
a = g.run(Path('.'))
print(a['numeric_diagnostic_passes'])
for row in a['results']:
    if row['strategy']!='mean_reversion' or 'gas' in row['scenario']:continue
    path=Path('reports/backtests')/(row['scenario']+'_mean_reversion_equity.csv')
    marks=g.equity_marks(g.read_csv(path.read_bytes()))
    logs,start,end=g.full_calendar_log_returns(marks)
    returns=list(map(math.expm1,logs))
    records=[dict(date=date(1970,1,1)+timedelta(days=start//86400+i),gross_return_pct=100*r,cost_pct=0) for i,r in enumerate(returns)]
    out=ca.audit_daily_returns(records,dict(marks)[start])
    assert abs(out['net_geometric_daily_pct']-row['full_utc_day_geometric_return_pct'])<1e-8
    print(row['scenario'],out['net_geometric_daily_pct'],math.sqrt(365)*statistics.mean(returns)/statistics.stdev(returns))
path=next(Path('reports/strat01').glob('*daily-disagreement/all_attempts.json'))
d=json.loads(path.read_bytes())
assert p.digest(p.PROTOCOL)==d['protocol_sha256'] and p.digest(p.__file__)==d['script_sha256']
print(p.digest(path),p.digest(p.PROTOCOL))
for row in d['continuous_account_summaries']:
    if 'gates' not in row:continue
    events=[e for e in d['events'] if row['first_utc']<=e['signal_utc']<row['soft_lock_utc'] and e['disposition']=='SCORED']
    assert len(events)==row['closed_cycles']
    cash=100
    for e in events:
        assert e['entry_utc']<row['soft_lock_utc']
        debit=min(20,.2*cash,cash-10)
        cash+=debit*e['modeled_trade_returns'][row['cost']]['loser_net_return_per_debit']
    if events[-1]['exit_utc']>row['soft_lock_utc']:
        print(row['cost'],'scheduled/early delta',cash-row['ending_cash_usd'])
    else:assert abs(cash-row['ending_cash_usd'])<1e-10
    assert math.isclose(math.expm1(math.log(row['ending_cash_usd']/100)/row['days']),row['geometric_daily_net_return'],abs_tol=1e-14)
    print(row['cost'],len(events),row['ending_cash_usd'])
```
