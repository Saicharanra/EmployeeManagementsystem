from decimal import Decimal

import django.core.validators
from django.db import migrations, models


def normalize_existing_attendance(apps, schema_editor):
    Attendance = apps.get_model('attendance', 'Attendance')
    status_map = {
        'present': 'Present',
        'absent': 'Absent',
        'half_day': 'Half Day',
        'leave': 'On Leave',
    }
    from datetime import datetime
    from decimal import ROUND_HALF_UP

    for record in Attendance.objects.all():
        record.status = status_map.get(record.status, record.status)
        if record.check_in and record.check_out and record.attendance_date:
            start_dt = datetime.combine(record.attendance_date, record.check_in)
            end_dt = datetime.combine(record.attendance_date, record.check_out)
            if end_dt > start_dt:
                hours = Decimal((end_dt - start_dt).total_seconds()) / Decimal('3600')
                record.total_working_hours = hours.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        record.save(update_fields=['status', 'total_working_hours'])


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0001_initial'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='attendance',
            name='unique_employee_attendance_per_date',
        ),
        migrations.RemoveIndex(
            model_name='attendance',
            name='attendance__employe_08d913_idx',
        ),
        migrations.RemoveIndex(
            model_name='attendance',
            name='attendance__date_3889e6_idx',
        ),
        migrations.RenameField(
            model_name='attendance',
            old_name='date',
            new_name='attendance_date',
        ),
        migrations.RenameField(
            model_name='attendance',
            old_name='check_in_time',
            new_name='check_in',
        ),
        migrations.RenameField(
            model_name='attendance',
            old_name='check_out_time',
            new_name='check_out',
        ),
        migrations.AddField(
            model_name='attendance',
            name='total_working_hours',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                max_digits=5,
                validators=[django.core.validators.MinValueValidator(Decimal('0.00'))],
            ),
        ),
        migrations.AlterField(
            model_name='attendance',
            name='status',
            field=models.CharField(
                choices=[
                    ('Present', 'Present'),
                    ('Absent', 'Absent'),
                    ('Half Day', 'Half Day'),
                    ('On Leave', 'On Leave'),
                ],
                db_index=True,
                default='Present',
                max_length=20,
            ),
        ),
        migrations.AlterModelOptions(
            name='attendance',
            options={'ordering': ['-attendance_date', 'employee__last_name', 'employee__first_name']},
        ),
        migrations.AddIndex(
            model_name='attendance',
            index=models.Index(fields=['employee', 'attendance_date'], name='attendance__employe_37ed17_idx'),
        ),
        migrations.AddIndex(
            model_name='attendance',
            index=models.Index(fields=['attendance_date', 'status'], name='attendance__attenda_f3ac94_idx'),
        ),
        migrations.AddConstraint(
            model_name='attendance',
            constraint=models.UniqueConstraint(
                fields=('employee', 'attendance_date'),
                name='unique_employee_attendance_per_date',
            ),
        ),
        migrations.RunPython(normalize_existing_attendance, migrations.RunPython.noop),
    ]
