from app import create_app
import os
from dotenv import load_dotenv

load_dotenv()

print("SUPABASE_URL =", os.getenv("SUPABASE_URL"))
print("SUPABASE_PUBLISHABLE_KEY exists =", bool(os.getenv("SUPABASE_PUBLISHABLE_KEY")))
print("SUPABASE_PUBLISHABLE_KEY prefix =", (os.getenv("SUPABASE_PUBLISHABLE_KEY") or "")[:12])
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000, debug=True)