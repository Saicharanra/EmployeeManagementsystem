from django.core.exceptions import ValidationError
from django.db import models


class Department(models.Model):
    """Represents an organizational department containing employees."""

    name = models.CharField(max_length=120, unique=True, db_index=True)
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['name']),
        ]

    def clean(self):
        super().clean()
        if self.name:
            normalized = self.name.strip()
            qs = Department.objects.filter(name__iexact=normalized)
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError({'name': 'A department with this name already exists.'})
            self.name = normalized

    def save(self, *args, **kwargs):
        if self.name:
            self.name = self.name.strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
