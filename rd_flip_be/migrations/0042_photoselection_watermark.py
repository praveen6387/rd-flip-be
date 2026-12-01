from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("rd_flip_be", "0041_selectionphoto_category")]
    operations = [
        migrations.AddField(model_name="photoselection", name="watermark_kind", field=models.CharField(blank=True, default="", max_length=10)),
        migrations.AddField(model_name="photoselection", name="watermark_text", field=models.CharField(blank=True, default="", max_length=120)),
        migrations.AddField(model_name="photoselection", name="watermark_logo_url", field=models.CharField(blank=True, default="", max_length=500)),
    ]
