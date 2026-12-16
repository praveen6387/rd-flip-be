from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("rd_flip_be", "0044_photoselection_client_download")]

    operations = [
        migrations.AddField(
            model_name="flipbook",
            name="song_start",
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="flipbook",
            name="song_end",
            field=models.FloatField(blank=True, null=True),
        ),
    ]
