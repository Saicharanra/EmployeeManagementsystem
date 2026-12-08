import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def normalize_existing_leaves(apps, schema_editor):
    Leave = apps.get_model('leaves', 'Leave')
    type_map = {
        'casual': 'Casual',
        'sick': 'Sick',
        'earned': 'Earned',
        'unpaid': 'Unpaid',
    }
    status_map = {
        'pending': 'Pending',
        'approved': 'Approved',
        'rejected': 'Rejected',
        'cancelled': 'Cancelled',
    }
    for item in Leave.objects.all():
        item.leave_type = type_map.get(item.leave_type, item.leave_type)
        item.status = status_map.get(item.status, item.status)
        if item.status in ('Approved', 'Rejected') and item.reviewed_at is None:
            item.reviewed_at = item.updated_at or item.applied_at
        item.save(update_fields=['leave_type', 'status', 'reviewed_at'])


class Migration(migrations.Migration):

    dependencies = [
        ('leaves', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveIndex(
            model_name='leaverequest',
            name='leaves_leav_employe_7236fb_idx',
        ),
        migrations.RemoveIndex(
            model_name='leaverequest',
            name='leaves_leav_start_d_96457d_idx',
        ),
        migrations.RenameModel(
            old_name='LeaveRequest',
            new_name='Leave',
        ),
        migrations.RenameField(
            model_name='leave',
            old_name='approved_by',
            new_name='reviewed_by',
        ),
        migrations.RenameField(
            model_name='leave',
            old_name='created_at',
            new_name='applied_at',
        ),
        migrations.AddField(
            model_name='leave',
            name='review_comment',
            field=models.TextField(blank=True, default=''),
        ),
        migrations.AddField(
            model_name='leave',
            name='reviewed_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='leave',
            name='leave_type',
            field=models.CharField(
                choices=[
                    ('Casual', 'Casual'),
                    ('Sick', 'Sick'),
                    ('Earned', 'Earned'),
                    ('Unpaid', 'Unpaid'),
                ],
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name='leave',
            name='reviewed_by',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='reviewed_leave_requests',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name='leave',
            name='status',
            field=models.CharField(
                choices=[
                    ('Pending', 'Pending'),
                    ('Approved', 'Approved'),
                    ('Rejected', 'Rejected'),
                    ('Cancelled', 'Cancelled'),
                ],
                db_index=True,
                default='Pending',
                max_length=20,
            ),
        ),
        migrations.AlterModelOptions(
            name='leave',
            options={'ordering': ['-applied_at']},
        ),
        migrations.AddIndex(
            model_name='leave',
            index=models.Index(fields=['employee', 'status'], name='leaves_leav_employe_d3bf49_idx'),
        ),
        migrations.AddIndex(
            model_name='leave',
            index=models.Index(fields=['start_date', 'end_date'], name='leaves_leav_start_d_b9a7ca_idx'),
        ),
        migrations.RunPython(normalize_existing_leaves, migrations.RunPython.noop),
    ]
