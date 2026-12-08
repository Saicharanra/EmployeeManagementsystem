"""Environment-aware settings selector (defaults to dev unless DJANGO_ENV=production)."""

import os

if os.environ.get('DJANGO_ENV', 'development').strip().lower() == 'production':
    from .prod import *  # noqa: F401, F403
else:
    from .dev import *  # noqa: F401, F403
