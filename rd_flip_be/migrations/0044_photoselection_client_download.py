from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("rd_flip_be", "0043_photoselection_reopen_request")]
    operations = [
        migrations.AddField(model_name="photoselection", name="client_download_enabled", field=models.BooleanField(default=True)),
    ]
