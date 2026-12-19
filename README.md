# استوديو GeoJSON وGIS ببايثون | Python GeoJSON & GIS Studio

**المبرمج مرتضى · Programmer Mortada**

🔗 المعاينة الحية / Live preview: https://murtaza-omr.github.io/python-geojson-gis-studio/

## بالعربي

أداة حقيقية لتحليل بيانات GeoJSON مثل أدوات geojson.io وMapshaper الشائعة في أمريكا وأوروبا، بواجهة عربية كاملة وإنجليزية. كل الحساب محلي في متصفحك على بياناتك الفعلية:

- **لوحة تحكم حية بارزة**: عدد العناصر، نسبة السليمة، النقاط، أنواع الأشكال، طول المسارات والمحيطات بـHaversine، مساحة المضلعات الكروية (نصف قطر الأرض 6371.0088 كم، الثقوب مطروحة)، قطر صندوق الإحاطة، اكتمال الخصائص، ودرجة صحة شفافة (100 − 12 لكل خطأ − 4 لكل تحذير)، مع رسوم متحركة.
- **تحقق RFC 7946**: البنية، مدى lon/lat، إغلاق حلقات المضلع واتجاه لفّها (قاعدة اليد اليمنى)، الحد الأدنى للنقاط، النقاط المكررة، اشتباه قلب lat/lng، الدقة الزائدة، وتطابق bbox المعلن.
- **خريطة عرض** ترسم أشكالك الحقيقية (إسقاط خطي للعرض فقط، معلن بصراحة) مع تظليل العنصر المختار.
- **جدول عناصر ومخطط خصائص**: نقاط وطول ومساحة ومركز لكل عنصر؛ وأنواع وامتلاء وقيم فريدة لكل مفتاح خاصية.
- **معالجة**: تبسيط Douglas–Peucker بتسامح بالدرجات، تقريب منازل الإحداثيات، فلترة بخاصية (يساوي/يحتوي/أكبر/أصغر/موجود) مع مقارنة فورية بالأصل.
- **اختبار نقطة داخل مضلع** بـray-casting مع احترام الثقوب وإعلان الحد.
- **توليد كود بايثون** GeoPandas/Shapely يعكس إعداداتك، وتصدير GeoJSON معالَج وCSV خصائص وتقرير JSON.
- **مساعد صابونة AI** 🔴 داخل المشروع يجيب عن المشروع وبياناتك الحالية محلياً، والأسئلة العامة عبر خدمة صابونة.
- ملف **`geojson_studio.py`** يعمل من سطر الأوامر بمكتبة بايثون القياسية فقط.

### طريقة الاستخدام
1. افتح رابط المعاينة؛ المثال الموسوم محمّل افتراضياً لتجربة الأدوات.
2. الصق GeoJSON الخاص بك (FeatureCollection أو Feature أو شكل واحد) أو ارفع ملف `.geojson`، ثم اضغط «حلّل الآن».
3. راجع لوحة التحكم والأخطاء والخريطة وجدول العناصر.
4. اضبط التبسيط/التقريب/الفلترة وقارن النتيجة بالأصل.
5. افحص أي نقطة داخل المضلعات، ثم صدّر أو انسخ كود بايثون.
6. من سطر الأوامر: `python3 geojson_studio.py input.geojson --tolerance 0.001 --precision 5 --filter kind=district --out processed.geojson --report report.json`

## English

A real GeoJSON analysis tool in the spirit of geojson.io and Mapshaper (common in the US/Europe), fully bilingual Arabic/English. Everything is computed locally in your browser on your actual data:

- **Prominent live dashboard**: feature count, error-free share, positions, geometry types, Haversine path/perimeter length, spherical polygon area (Earth radius 6371.0088 km, holes subtracted), bounding-box diagonal, property completeness, and a transparent health score (100 − 12 per error − 4 per warning), with animated charts.
- **RFC 7946 validation**: structure, lon/lat ranges, polygon ring closure and winding (right-hand rule), minimum positions, consecutive duplicates, suspected lat/lng swap, excess precision, and declared-bbox match.
- **Display map** drawing your real geometries (declared linear display projection) with selected-feature highlighting.
- **Feature table & property schema**: positions, length, area and center per feature; types, fill rate and unique values per property key.
- **Processing**: Douglas–Peucker simplification (tolerance in degrees), coordinate rounding, property filtering (equals/contains/greater/less/exists) with instant original-vs-processed comparison.
- **Point-in-polygon** ray-casting test respecting holes, with explicit boundary reporting.
- **Generated Python** GeoPandas/Shapely code reflecting your settings; export processed GeoJSON, properties CSV and a JSON report.
- **Sabouna AI assistant** 🔴 inside the project answering project/data questions locally and general questions via the Sabouna service.
- **`geojson_studio.py`** CLI companion using only the Python standard library.

### How to use
1. Open the live preview; a clearly labelled sample is loaded by default.
2. Paste your GeoJSON (FeatureCollection, Feature or single geometry) or upload a `.geojson` file, then click **Analyze now**.
3. Check the dashboard, issues, map and feature table.
4. Tune simplify/round/filter and compare against the original.
5. Test points against polygons, then export or copy the Python code.
6. CLI: `python3 geojson_studio.py input.geojson --point 44.3661 33.3152`

## التواصل | Contact

- Instagram: [@hd34](https://instagram.com/hd34)
- Phone: [+17633422732](tel:+17633422732)
- Phone: [+447576061496](tel:+447576061496)

**المبرمج مرتضى · Programmer Mortada**
