# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('lcm', '0008_document_cloud_path'),
    ]

    operations = [
        migrations.AddField(
            model_name='contract',
            name='is_deleted',
            field=models.BooleanField(default=False, db_index=True),
        ),
        migrations.AddField(
            model_name='contract',
            name='deleted_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name='contract',
            index=models.Index(fields=['is_deleted', 'lc'], name='lcm_contrac_is_dele_864868_idx'),
        ),
    ]
