"""
Seed script to create initial tenant and admin user for testing.

Run with: python -m scripts.seed
"""

import asyncio
import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select

from app.core.database import async_session_maker
from app.core.security import hash_password
from app.models import Tenant, TenantStatus, TenantType, User, UserRole

# Admin credentials - MUST be set via environment variables
ADMIN_EMAIL = os.environ.get("SEED_ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("SEED_ADMIN_PASSWORD")

if not ADMIN_PASSWORD:
    print("ERROR: SEED_ADMIN_PASSWORD environment variable is required")
    print("Set it before running: export SEED_ADMIN_PASSWORD='your-secure-password'")
    sys.exit(1)


async def seed():
    """Create initial tenant and admin user."""
    async with async_session_maker() as session:
        # Check if tenant already exists
        result = await session.execute(
            select(Tenant).where(Tenant.slug == "skyway-airlines")
        )
        tenant = result.scalar_one_or_none()

        if tenant:
            print("Tenant 'skyway-airlines' already exists")
        else:
            # Create tenant
            tenant = Tenant(
                name="SkyWay Airlines",
                slug="skyway-airlines",
                type=TenantType.AIRLINE,
                status=TenantStatus.ACTIVE,
                support_email="support@skyway.example.com",
                website="https://skyway.example.com",
                config={
                    "branding": {
                        "logo": None,
                        "primary_color": "#3B82F6",
                        "secondary_color": "#1E40AF",
                        "company_name": "SkyWay Airlines",
                    },
                    "voice": {
                        "welcome_message": "Thank you for calling SkyWay Airlines. How can I help you today?",
                        "persona": "professional",
                        "language": "en",
                    },
                    "channels": {
                        "voice": {"enabled": True},
                        "chat": {"enabled": True},
                        "email": {"enabled": True},
                        "sms": {"enabled": True},
                    },
                    "escalation": {
                        "frustration_threshold": 0.7,
                        "max_attempts": 3,
                        "vip_auto_escalate": False,
                        "human_queue_enabled": True,
                    },
                },
            )
            session.add(tenant)
            await session.flush()
            print(f"Created tenant: {tenant.name} (ID: {tenant.id})")

        # Check if admin user already exists
        result = await session.execute(
            select(User).where(
                User.tenant_id == tenant.id, User.email == ADMIN_EMAIL
            )
        )
        user = result.scalar_one_or_none()

        if user:
            print("Admin user already exists")
        else:
            # Create admin user
            user = User(
                tenant_id=tenant.id,
                email=ADMIN_EMAIL,
                password_hash=hash_password(ADMIN_PASSWORD),
                name="Admin User",
                role=UserRole.ADMIN,
                is_active=True,
                email_verified=True,
            )
            session.add(user)
            print(f"Created admin user: {user.email}")

        await session.commit()

    print("\nSeed completed!")
    print("\nYou can now log in with:")
    print(f"  Email: {ADMIN_EMAIL}")
    print("  Password: [the password you set in SEED_ADMIN_PASSWORD]")


if __name__ == "__main__":
    asyncio.run(seed())
