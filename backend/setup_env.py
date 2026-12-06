from pathlib import Path

from django.core.management.utils import get_random_secret_key

backend = Path(__file__).resolve().parent
template = (backend / ".env.example").read_text(encoding="utf-8")
content = template.replace("SECRET_KEY=\n", f"SECRET_KEY='{get_random_secret_key()}'\n")

try:
    with (backend / ".env").open("x", encoding="utf-8") as file:
        file.write(content)
except FileExistsError:
    print("backend/.env exists")
else:
    print("Created backend/.env")
