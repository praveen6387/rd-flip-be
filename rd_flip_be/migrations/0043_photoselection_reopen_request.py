from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("rd_flip_be", "0042_photoselection_watermark")]
    operations = [
        migrations.AddField(model_name="photoselection", name="reopen_requested_at", field=models.DateTimeField(blank=True, null=True)),
    ]
