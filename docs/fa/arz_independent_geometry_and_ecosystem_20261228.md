# Arz — ممیزی مستقل بازده مرکب و بررسی پروژه‌های بین‌المللی، ۸ دی ۱۴۰۵

## دامنه و تصمیم

این کار پژوهشی محدود بر دفترهای ذخیره‌شده و قبلاً دیده‌شدهٔ آزمون نهایی ۱۳
اکتبر است، نه بک‌تست تازهٔ بازار یا معاملهٔ واقعی. تصمیم **NO-GO**، سرمایهٔ
مجاز **صفر دلار** و معاملهٔ واقعی **DISABLED** است. هیچ سفارش، امضا، کیف پول،
خدمت پولی یا مجوز مالی ایجاد نشده است.

## آزمون محاسباتی جدید و قابل‌بازتولید

ابزار `scripts/strat01_geometric_robustness.py` مستقل از گزارش قبلی،
۱۸ Blob دقیق Git (۹ جفت دفتر ارزش حساب و معاملات بسته) را روی کامیت
`5aad1c1480b212caa784d570675ee9e94896de21` بررسی می‌کند. ترتیب متوالی
کندل‌های چهار‌ساعته، مرز روز UTC، مقدار متناهی، تطابق وجه نقد با ارزش موقعیت،
نبود توقف و یکتایی معامله بررسی می‌شوند. بازده لگاریتمی کل حساب فقط برای
روزهای کامل محاسبه می‌شود؛ روز غایب صفر فرض نمی‌شود.

Bootstrap بلوکی چرخشی با بذر ثابت، بلوک هفت‌روزه، ۲۰ هزار تکرار برای هر
سناریو و اصلاح Bonferroni برای ۹ مقایسه، حد پایین تشخیصی بازده مرکب روزانه
را می‌دهد. این محاسبه تقریبی روی تاریخچه‌ای کوتاه و قبلاً دیده‌شده است؛
مستقل‌بودن نمونه، ایستایی، مزیت معاملاتی و بازده آینده را اثبات نمی‌کند.

هر ۹ سناریو دارای ۳۳ روز کامل UTC در دفتر مشتق‌شده هستند. حد پایین تشخیصی
همه غیرمثبت است، همه شرط ۱۰۰ چرخهٔ بسته را رد می‌کنند و هیچ سناریویی همهٔ
معیارهای عددی را نمی‌گذراند.

| استراتژی / هزینه | بازده کل ثبت‌شده | بازده مرکب روز کامل | حد پایین اصلاح‌شده | چرخه بسته |
|---|---:|---:|---:|---:|
| بازگشت به میانگین / عادی | +۰٫۱۴۲۷٪ | +۰٫۰۰۴۸٪ | −۰٫۰۹۰۶٪ | ۴ |
| بازگشت به میانگین / دوبرابر | −۰٫۱۷۷۷٪ | −۰٫۰۰۳۷٪ | −۰٫۰۹۶۱٪ | ۴ |
| مومنتوم / عادی | −۱٫۸۴۶۳٪ | −۰٫۰۵۶۵٪ | −۰٫۱۷۰۸٪ | ۶ |
| روند / عادی | −۲٫۴۴۴۳٪ | −۰٫۰۶۸۰٪ | −۰٫۱۴۸۵٪ | ۶ |

این بخش قسمتی از روش ارزیابی استحکام عددی B10 را پوشش می‌دهد، اما همهٔ
آداپتورهای تصمیم مالی مثبت را تکمیل نمی‌کند. هیچ کاندید و روز واجد شرایطی
استنتاج نشده است؛ دادهٔ خام دقیق، OOS دیده‌نشده، هزینهٔ اجرایی و کارکرد
آینده‌نگر هنوز اثبات نشده‌اند.

فایل نتیجه: `reports/strat01/2026-12-28-independent-geometry/diagnostic.json`.

اجرای واقعی محلی: ۱۳ آزمون متمرکز موفق؛ اجرای کامل کل مخزن در این میزبان
ادعا نشده است. برای بازتولید از ریشهٔ مخزن و مسیر خروجی جدید استفاده کنید:

```sh
PYTHONPATH=src:. python3 -m unittest discover -s tests -p test_strat01_geometric_robustness.py -v
python3 scripts/strat01_geometric_robustness.py --output /tmp/arz-geometric-new.json
```

## بررسی طراحی پروژه‌های متن‌باز بین‌المللی

این پروژه‌ها مرجع طراحی هستند، نه شاهد سوددهی. هیچ کد شخص ثالثی در Arz
وارد یا اجرا نشده است؛ مجوز نسخهٔ دقیق و شرایط داده پیش از استفاده بررسی شود.

| پروژه | وضعیت مجوز | کاربرد پیشنهادی برای Arz |
|---|---|---|
| [Hummingbot/Gateway](https://github.com/hummingbot/gateway) | Apache-2.0 | Quote استاندارد DEX، فقط خواندنی |
| [Web3 Ethereum DeFi](https://github.com/tradingstrategy-ai/web3-ethereum-defi) | MIT | اعتبارسنجی مستقل Quote، قرارداد و رابط Uniswap |
| [Trading Strategy](https://github.com/tradingstrategy-ai/trading-strategy)، [Trade Executor](https://github.com/tradingstrategy-ai/trade-executor) | AGPL / شرایط چندمجوزی | بنچمارک و دادهٔ بیرونی مستقل، نه کپی مستقیم در MIT |
| [NautilusTrader](https://github.com/nautechsystems/nautilus_trader) | LGPL-3.0 | بازپخش قطعی، مدل تأخیر و Fill |
| [Freqtrade](https://github.com/freqtrade/freqtrade) | GPL-3.0 | روش کشف نگاه به آینده و Warm-up، نه کپی کد |
| [Jesse](https://github.com/jesse-ai/jesse) | MIT | مونت‌کارلو و کنترل ورود تصادفی |
| [VeighNa / vn.py](https://github.com/vnpy/vnpy) — چین | MIT | معماری رویدادمحور ماژولار |
| [WonderTrader](https://github.com/wondertrader/wondertrader) — چین | MIT | رویداد، ذخیرهٔ داده و بازنمونه‌گیری |
| [WISEPLAT](https://github.com/WISEPLAT/backtrader_binance) — روسی‌زبان | MIT | مرجع دادهٔ صرافی متمرکز، نه اجرا روی DEX |
| [Tinkoff Invest SDK](https://github.com/Tinkoff/invest-python) — روسیه | Apache-2.0 | مرجع معماری ارتباطات و async |
| [مستندات API نوبیتکس](https://github.com/nobitex/docs-api) — ایران | مستندات عمومی | مرجع دادهٔ منطقه‌ای؛ مجوز و صلاحیت مستقل |
| [Nobitex Mock Exchange](https://github.com/Amirhat/nobitex-mock-exchange) | تأیید نشده | مرجع تزریق خطا فقط در سطح طراحی |
| [Squid SDK](https://github.com/subsquid/squid-sdk) | Apache-2.0 | آرشیو مجاز و نمایه‌سازی مقاوم در برابر reorg |
| [Ethereum ETL](https://github.com/blockchain-etl/ethereum-etl) | MIT | تطبیق بلاک، Receipt و لاگ‌ها |
| [CCXT](https://github.com/ccxt/ccxt) | MIT | مقایسه با دادهٔ CEX، نه شاهد Fill واقعی DEX |

مجوزهای فعلی StockSharp (اختصاصی)، OsEngine (سفارشی) و vectorbt دارای
Commons Clause را با MIT یکسان فرض نکنید.

## اولویت‌های عملیاتی

۱. RPC رایگان عمومی Base طبق [مستندات رسمی](https://docs.base.org/get-started/connect-to-base)
محدودیت نرخ و ضمانت عملیاتی ناکافی دارد. منبع پایدار و مجاز یا نود مستقل
دارای ظرفیت واقعی لازم است؛ تعویض پیاپی endpoint راه‌حل نیست. [نود Base](https://github.com/base/base)
و [شرایط نگهداری Snapshot](https://docs.base.org/specifications/node-operators/snapshots).
۲. آدرس و ABI درست را مستقل بررسی کنید؛ [IQuoterV2](https://github.com/Uniswap/v3-periphery/blob/main/contracts/interfaces/IQuoterV2.sol)
Quote و تخمین می‌دهد، نه receipt پرداخت‌شده.
۳. هزینهٔ L2، L1، اپراتور (در صورت اعمال)، اسلیپیج، شکست و تأخیر جداگانه
ثبت شوند؛ [مستندات هزینه OP Stack](https://docs.optimism.io/op-stack/transactions/fees).
۴. فرضیه، تقسیم‌بندی، دادهٔ خام و تعداد مقایسه‌ها پیش از دیدن دادهٔ جدید
ثابت شوند؛ روش [Lookahead analysis](https://docs.freqtrade.io/en/2026.3/lookahead-analysis/)
و بازپخش قطعی برای تست علیت استفاده شود.
۵. پس از دادهٔ جفت‌شدهٔ متوالی و معتبر، دفتر کامل هزینه‌دار مستقل و حد
عدم‌قطعیت محاسبه شود، سپس روزهای واقعی پیپرترید واجد شرایط جمع‌آوری شوند.
هیچ پیشنهاد سرمایه‌گذاری واقعی در این نقطه پشتیبانی نمی‌شود.
