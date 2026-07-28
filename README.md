# بوابة نتيجة الثانوية العامة

تطبيق عربي سريع لعرض نتائج الثانوية العامة، مصمم ليعمل بدون جلسات (stateless) خلف Nginx مع PostgreSQL وRedis. الواجهة تستعلم برقم الجلوس أو بجزء من الاسم، ولا تُظهر إلا حقول النتيجة المطلوبة.

## التشغيل

1. انسخ `.env.example` إلى `.env` وغيّر كلمات المرور قبل أي نشر فعلي.
   عند النشر غيّر `TRUSTED_HOSTS` إلى اسم نطاقك، و`CORS_ORIGINS` إلى نطاق الواجهة المسموح له فقط.
2. أنشئ مجلد `data` وضع داخله ملف النتائج، مثلاً `data/results.xlsx`.
3. شغّل الخدمات:

```bash
docker compose up -d --build
```

4. بعد أن تصبح خدمة `backend` جاهزة، نفّذ الاستيراد المتدفق (مرة واحدة لكل ملف):

```bash
docker compose exec backend python scripts/import_data.py /data/results.xlsx
```

الاستيراد يقرأ XLSX في وضع streaming، ويُدخل السجلات على دفعات من 10,000 صف، وينظف المسافات والأرقام العربية، ثم يحسب النسبة والترتيب للطلاب الذين حالتهم تحتوي على `ناجح`. إعادة تشغيل الاستيراد تستبدل البيانات السابقة بأمان، فلا تتكرر السجلات.

افتح الموقع على `http://localhost`. افحص الجاهزية عبر `http://localhost/api/health`.

## الأداء والنشر

- `seating_no` مفتاح أساسي؛ البحث به عملية ثابتة وسريعة. البحث بالاسم يستخدم فهرس PostgreSQL trigram ويعيد 20 نتيجة كحد أقصى.
- محرك SQLAlchemy يفعّل connection pooling، وRedis يخزن نتائج أرقام الجلوس 10 دقائق افتراضياً.
- Nginx يفعّل الضغط وتخزين أصول Next.js مؤقتاً وrate limit للـ API. عدّل قيمة `rate=20r/m` حسب سياسة الموقع.
- للإنتاج استخدم Cloudflare أمام الخادم، وTLS certificate (مثل Certbot) وأضف server block على 443 مع إعادة توجيه HTTP إلى HTTPS. لا تنشر منفذ PostgreSQL أو Redis للعامة.
- للتوسع الأفقي شغّل أكثر من نسخة `backend` وراء load balancer؛ التطبيق لا يحتفظ بحالة محلية.

## النشر على Vercel وRender

استخدم `render.yaml` لإنشاء خدمة API وقاعدة PostgreSQL وRedis على Render. بعد نجاح نشر الـAPI أضف `api.nassergamal.com` كـ Custom Domain في Render، ثم انسخ قيمة CNAME التي يعرضها Render إلى مزود DNS. لا تخمّن هذه القيمة لأنها خاصة بالخدمة.

انشر مجلد `frontend` كمشروع Next.js على Vercel واضبط متغير الإنتاج `NEXT_PUBLIC_API_URL=https://api.nassergamal.com/api`. أضف `nassergamal.com` و`www.nassergamal.com` كنطاقين في Vercel. تحتاج بيئة الإنتاج إلى HTTPS فقط؛ Vercel وRender يصدران الشهادات بعد نجاح التحقق من DNS.

## تغيير السنة أو الملف

السكربت يدعم CSV وXLSX، ويتوقع `seating_no`, `arabic_name`, `total_degree`, `student_case_desc` (ويدعم المسميات العربية الشائعة). غيّر `TOTAL_MAX_DEGREE` من `.env` لو اختلفت الدرجة النهائية ثم أعد الاستيراد.

## تنبيه خصوصية

راجع قانونية نشر البيانات وموافقة الجهة المالكة قبل إتاحة الملف للعامة. لا تضف أعمدة شخصية حساسة إلى واجهة الـ API أو جدول النتائج المعروض.
