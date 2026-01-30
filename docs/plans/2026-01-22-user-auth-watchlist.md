# User Authentication & Watchlist Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add user registration/login system with JWT authentication, user-specific portfolios and watchlists, and integrate watchlist stocks into AI decision stock pool.

**Architecture:**
- Backend: FastAPI + JWT (python-jose) + bcrypt password hashing
- Frontend: Zustand auth store + localStorage token storage
- Database: SQLAlchemy async models with user_id foreign keys
- Current global state (state.py) will be refactored to user-specific database operations

**Tech Stack:**
- Backend: python-jose[cryptography], passlib[bcrypt], pydantic schemas
- Frontend: Next.js 14, Zustand, TypeScript
- Database: SQLite with SQLAlchemy async ORM

---

## Phase 1: Backend Authentication Foundation

### Task 1: Add Auth Dependencies

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/backend/pyproject.toml:6-25`

**Step 1: Add auth packages to dependencies**

```toml
dependencies = [
    "fastapi>=0.109.0",
    "uvicorn>=0.27.0",
    "pydantic>=2.5.0",
    "pydantic-settings>=2.1.0",
    "sqlalchemy>=2.0.0",
    "aiosqlite>=0.19.0",
    "pandas>=2.0.0",
    "numpy>=1.24.0",
    "redis>=5.0.0",
    "pyyaml>=6.0.0",
    "python-multipart>=0.0.6",
    "websockets>=12.0",
    "httpx>=0.26.0",
    "claude-agent-sdk>=0.1.0",
    "akshare>=1.12.0",
    "backtrader>=1.9.78",
    "langgraph>=0.0.30",
    "openai>=1.10.0",
    # Auth dependencies
    "python-jose[cryptography]>=3.3.0",
    "passlib[bcrypt]>=1.7.4",
]
```

**Step 2: Install dependencies**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/pip install -e .`
Expected: Successfully installed python-jose passlib bcrypt

**Step 3: Commit**

```bash
git add backend/pyproject.toml
git commit -m "chore: add JWT and password hashing dependencies"
```

---

### Task 2: Add Auth Settings

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/core/config.py`

**Step 1: Read current config file**

**Step 2: Add JWT settings to Settings class**

Add these fields to the Settings class:

```python
# JWT Settings
jwt_secret_key: str = "your-secret-key-change-in-production"
jwt_algorithm: str = "HS256"
jwt_access_token_expire_minutes: int = 60 * 24  # 24 hours
```

**Step 3: Verify settings load correctly**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -c "from app.core.config import settings; print(settings.jwt_secret_key)"`
Expected: your-secret-key-change-in-production

**Step 4: Commit**

```bash
git add backend/app/core/config.py
git commit -m "feat: add JWT configuration settings"
```

---

### Task 3: Create User Model

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/backend/app/models/user.py`
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/models/__init__.py`

**Step 1: Write the User model test**

Create: `/Users/uc/Documents/AlphaMate/backend/tests/models/test_user.py`

```python
"""Tests for User model."""
import pytest
from sqlalchemy import inspect
from app.models.user import User
from app.core.database import Base


def test_user_model_exists():
    """User model should be defined."""
    assert User is not None
    assert User.__tablename__ == "users"


def test_user_model_columns():
    """User model should have required columns."""
    mapper = inspect(User)
    columns = {c.key for c in mapper.columns}

    required = {"id", "username", "email", "hashed_password", "is_active", "created_at"}
    assert required.issubset(columns)


def test_user_model_inherits_base():
    """User model should inherit from Base."""
    assert issubclass(User, Base)
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_user.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'app.models.user'"

**Step 3: Create User model**

Create `/Users/uc/Documents/AlphaMate/backend/app/models/user.py`:

```python
"""User model for AlphaMate."""

from datetime import datetime
from typing import Optional

from sqlalchemy import String, Integer, Float, Boolean, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class User(Base):
    """User model for authentication and user-specific data."""

    __tablename__ = "users"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Authentication
    username: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)

    # Profile
    full_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Account status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Trading settings
    initial_capital: Mapped[float] = mapped_column(
        Float, default=100000.0, nullable=False
    )
    cash: Mapped[float] = mapped_column(Float, default=100000.0, nullable=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, onupdate=func.now()
    )
    last_login: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, username={self.username})>"
```

**Step 4: Update models __init__.py**

Add to `/Users/uc/Documents/AlphaMate/backend/app/models/__init__.py`:

```python
from app.models.user import User

# Add "User" to __all__ list
```

**Step 5: Run test to verify it passes**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_user.py -v`
Expected: PASS

**Step 6: Commit**

```bash
git add backend/app/models/user.py backend/app/models/__init__.py backend/tests/models/test_user.py
git commit -m "feat: add User model for authentication"
```

---

### Task 4: Create Watchlist Model

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/backend/app/models/watchlist.py`
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/models/__init__.py`

**Step 1: Write the Watchlist model test**

Create: `/Users/uc/Documents/AlphaMate/backend/tests/models/test_watchlist.py`

```python
"""Tests for Watchlist model."""
import pytest
from sqlalchemy import inspect
from app.models.watchlist import Watchlist
from app.core.database import Base


def test_watchlist_model_exists():
    """Watchlist model should be defined."""
    assert Watchlist is not None
    assert Watchlist.__tablename__ == "watchlists"


def test_watchlist_model_columns():
    """Watchlist model should have required columns."""
    mapper = inspect(Watchlist)
    columns = {c.key for c in mapper.columns}

    required = {"id", "user_id", "ticker", "market_id", "created_at"}
    assert required.issubset(columns)


def test_watchlist_has_user_foreign_key():
    """Watchlist should have user_id foreign key."""
    mapper = inspect(Watchlist)
    fks = {fk.parent.key for fk in mapper.columns["user_id"].foreign_keys}
    assert "users.id" in {str(fk) for fk in mapper.columns["user_id"].foreign_keys}
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_watchlist.py -v`
Expected: FAIL with ModuleNotFoundError

**Step 3: Create Watchlist model**

Create `/Users/uc/Documents/AlphaMate/backend/app/models/watchlist.py`:

```python
"""Watchlist model for AlphaMate."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    String, Integer, Float, Boolean, DateTime, Text,
    ForeignKey, Index, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class Watchlist(Base):
    """Watchlist model for user's watched stocks."""

    __tablename__ = "watchlists"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Foreign keys
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    market_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("markets.id"),
        nullable=False
    )

    # Stock info
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # User notes
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Alert settings
    alert_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alert_price_upper: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    alert_price_lower: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, onupdate=func.now()
    )

    # Constraints and indexes
    __table_args__ = (
        UniqueConstraint("user_id", "ticker", name="uq_user_watchlist_ticker"),
        Index("ix_watchlist_user_ticker", "user_id", "ticker"),
    )

    def __repr__(self) -> str:
        return f"<Watchlist(id={self.id}, user_id={self.user_id}, ticker={self.ticker})>"
```

**Step 4: Update models __init__.py**

Add `Watchlist` to imports and `__all__` in `/Users/uc/Documents/AlphaMate/backend/app/models/__init__.py`

**Step 5: Run test to verify it passes**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_watchlist.py -v`
Expected: PASS

**Step 6: Commit**

```bash
git add backend/app/models/watchlist.py backend/app/models/__init__.py backend/tests/models/test_watchlist.py
git commit -m "feat: add Watchlist model for user stock lists"
```

---

### Task 5: Add user_id to Position Model

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/models/position.py`

**Step 1: Write test for user_id in Position**

Create: `/Users/uc/Documents/AlphaMate/backend/tests/models/test_position_user.py`

```python
"""Tests for Position model user relationship."""
import pytest
from sqlalchemy import inspect
from app.models.position import Position


def test_position_has_user_id():
    """Position model should have user_id column."""
    mapper = inspect(Position)
    columns = {c.key for c in mapper.columns}
    assert "user_id" in columns


def test_position_user_id_is_foreign_key():
    """Position.user_id should be a foreign key to users."""
    mapper = inspect(Position)
    user_id_col = mapper.columns["user_id"]
    fk_targets = {str(fk.target_fullname) for fk in user_id_col.foreign_keys}
    assert "users.id" in fk_targets
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_position_user.py -v`
Expected: FAIL with AssertionError (user_id not in columns)

**Step 3: Add user_id to Position model**

Modify `/Users/uc/Documents/AlphaMate/backend/app/models/position.py`:

Add import:
```python
from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, Index, UniqueConstraint
```

Add after market_id field:
```python
# Foreign key to user
user_id: Mapped[int] = mapped_column(
    Integer,
    ForeignKey("users.id", ondelete="CASCADE"),
    nullable=False,
    index=True
)
```

Update `__table_args__`:
```python
__table_args__ = (
    UniqueConstraint("user_id", "market_id", "ticker", name="uq_user_position"),
    Index("ix_positions_user_market_ticker", "user_id", "market_id", "ticker"),
)
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_position_user.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add backend/app/models/position.py backend/tests/models/test_position_user.py
git commit -m "feat: add user_id foreign key to Position model"
```

---

### Task 6: Add user_id to Trade Model

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/models/trade.py`

**Step 1: Write test for user_id in Trade**

Create: `/Users/uc/Documents/AlphaMate/backend/tests/models/test_trade_user.py`

```python
"""Tests for Trade model user relationship."""
import pytest
from sqlalchemy import inspect
from app.models.trade import Trade


def test_trade_has_user_id():
    """Trade model should have user_id column."""
    mapper = inspect(Trade)
    columns = {c.key for c in mapper.columns}
    assert "user_id" in columns


def test_trade_user_id_is_foreign_key():
    """Trade.user_id should be a foreign key to users."""
    mapper = inspect(Trade)
    user_id_col = mapper.columns["user_id"]
    fk_targets = {str(fk.target_fullname) for fk in user_id_col.foreign_keys}
    assert "users.id" in fk_targets
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_trade_user.py -v`
Expected: FAIL

**Step 3: Add user_id to Trade model**

Modify `/Users/uc/Documents/AlphaMate/backend/app/models/trade.py`:

Add after market_id field:
```python
# Foreign key to user
user_id: Mapped[int] = mapped_column(
    Integer,
    ForeignKey("users.id", ondelete="CASCADE"),
    nullable=False,
    index=True
)
```

Add index in `__table_args__` (if exists, add to tuple):
```python
Index("ix_trades_user_id", "user_id"),
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_trade_user.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add backend/app/models/trade.py backend/tests/models/test_trade_user.py
git commit -m "feat: add user_id foreign key to Trade model"
```

---

### Task 7: Add user_id to Decision Model

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/models/decision.py`

**Step 1: Write test for user_id in Decision**

Create: `/Users/uc/Documents/AlphaMate/backend/tests/models/test_decision_user.py`

```python
"""Tests for Decision model user relationship."""
import pytest
from sqlalchemy import inspect
from app.models.decision import Decision


def test_decision_has_user_id():
    """Decision model should have user_id column."""
    mapper = inspect(Decision)
    columns = {c.key for c in mapper.columns}
    assert "user_id" in columns


def test_decision_user_id_is_foreign_key():
    """Decision.user_id should be a foreign key to users."""
    mapper = inspect(Decision)
    user_id_col = mapper.columns["user_id"]
    fk_targets = {str(fk.target_fullname) for fk in user_id_col.foreign_keys}
    assert "users.id" in fk_targets
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_decision_user.py -v`
Expected: FAIL

**Step 3: Add user_id to Decision model**

Modify `/Users/uc/Documents/AlphaMate/backend/app/models/decision.py`:

Add after market_id field:
```python
# Foreign key to user
user_id: Mapped[int] = mapped_column(
    Integer,
    ForeignKey("users.id", ondelete="CASCADE"),
    nullable=False,
    index=True
)
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/models/test_decision_user.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add backend/app/models/decision.py backend/tests/models/test_decision_user.py
git commit -m "feat: add user_id foreign key to Decision model"
```

---

### Task 8: Create Auth Service

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/backend/app/services/auth.py`

**Step 1: Write test for auth service**

Create: `/Users/uc/Documents/AlphaMate/backend/tests/services/test_auth.py`

```python
"""Tests for auth service."""
import pytest
from app.services.auth import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


def test_hash_password():
    """hash_password should return a different string."""
    password = "test123"
    hashed = hash_password(password)
    assert hashed != password
    assert len(hashed) > 20


def test_verify_password_correct():
    """verify_password should return True for correct password."""
    password = "test123"
    hashed = hash_password(password)
    assert verify_password(password, hashed) is True


def test_verify_password_incorrect():
    """verify_password should return False for incorrect password."""
    hashed = hash_password("test123")
    assert verify_password("wrong", hashed) is False


def test_create_access_token():
    """create_access_token should return a JWT string."""
    token = create_access_token({"sub": "testuser", "user_id": 1})
    assert isinstance(token, str)
    assert len(token) > 50


def test_decode_access_token():
    """decode_access_token should return payload."""
    token = create_access_token({"sub": "testuser", "user_id": 1})
    payload = decode_access_token(token)
    assert payload["sub"] == "testuser"
    assert payload["user_id"] == 1


def test_decode_invalid_token():
    """decode_access_token should return None for invalid token."""
    payload = decode_access_token("invalid.token.here")
    assert payload is None
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/services/test_auth.py -v`
Expected: FAIL with ModuleNotFoundError

**Step 3: Create auth service**

Create `/Users/uc/Documents/AlphaMate/backend/app/services/auth.py`:

```python
"""Authentication service for AlphaMate."""

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt.

    Args:
        password: Plain text password

    Returns:
        Hashed password string
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against a hash.

    Args:
        plain_password: Plain text password to verify
        hashed_password: Hashed password to check against

    Returns:
        True if password matches, False otherwise
    """
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token.

    Args:
        data: Payload data to encode in token
        expires_delta: Optional custom expiration time

    Returns:
        Encoded JWT token string
    """
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm
    )
    return encoded_jwt


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT access token.

    Args:
        token: JWT token string to decode

    Returns:
        Decoded payload dict if valid, None otherwise
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm]
        )
        return payload
    except JWTError:
        return None
```

**Step 4: Create services __init__.py if not exists**

Ensure `/Users/uc/Documents/AlphaMate/backend/app/services/__init__.py` exists

**Step 5: Run test to verify it passes**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/services/test_auth.py -v`
Expected: PASS

**Step 6: Commit**

```bash
git add backend/app/services/auth.py backend/tests/services/test_auth.py
git commit -m "feat: add auth service with JWT and password hashing"
```

---

### Task 9: Create Auth Dependencies

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/backend/app/dependencies/auth.py`
- Create: `/Users/uc/Documents/AlphaMate/backend/app/dependencies/__init__.py`

**Step 1: Create dependencies directory and __init__.py**

Create `/Users/uc/Documents/AlphaMate/backend/app/dependencies/__init__.py`:

```python
"""FastAPI dependencies for AlphaMate."""

from app.dependencies.auth import get_current_user, get_current_user_optional

__all__ = ["get_current_user", "get_current_user_optional"]
```

**Step 2: Create auth dependencies**

Create `/Users/uc/Documents/AlphaMate/backend/app/dependencies/auth.py`:

```python
"""Authentication dependencies for FastAPI."""

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.user import User
from app.services.auth import decode_access_token

# OAuth2 scheme - token URL is where users POST to get a token
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Get the current authenticated user.

    Args:
        token: JWT token from Authorization header
        db: Database session

    Returns:
        Current User object

    Raises:
        HTTPException: If token is invalid or user not found
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id: int | None = payload.get("user_id")
    if user_id is None:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )

    return user


async def get_current_user_optional(
    token: str | None = Depends(oauth2_scheme_optional),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """Get the current user if authenticated, otherwise None.

    Useful for endpoints that work with or without authentication.

    Args:
        token: Optional JWT token from Authorization header
        db: Database session

    Returns:
        Current User object if authenticated, None otherwise
    """
    if token is None:
        return None

    payload = decode_access_token(token)
    if payload is None:
        return None

    user_id: int | None = payload.get("user_id")
    if user_id is None:
        return None

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        return None

    return user
```

**Step 3: Commit**

```bash
git add backend/app/dependencies/
git commit -m "feat: add auth dependencies for protected routes"
```

---

### Task 10: Create Auth API Endpoints

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/backend/app/api/auth.py`
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/api/__init__.py`
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/main.py`

**Step 1: Write test for auth endpoints**

Create: `/Users/uc/Documents/AlphaMate/backend/tests/api/test_auth.py`

```python
"""Tests for auth API endpoints."""
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import init_db, get_engine, Base


@pytest.fixture(autouse=True)
async def setup_db():
    """Setup test database."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.mark.asyncio
async def test_register_user():
    """POST /api/auth/register should create a new user."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.post("/api/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123"
        })
        assert response.status_code == 201
        data = response.json()
        assert data["username"] == "testuser"
        assert "id" in data


@pytest.mark.asyncio
async def test_login_user():
    """POST /api/auth/login should return access token."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Register first
        await client.post("/api/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123"
        })

        # Login
        response = await client.post("/api/auth/login", data={
            "username": "testuser",
            "password": "password123"
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_get_me():
    """GET /api/auth/me should return current user."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Register
        await client.post("/api/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123"
        })

        # Login
        login_resp = await client.post("/api/auth/login", data={
            "username": "testuser",
            "password": "password123"
        })
        token = login_resp.json()["access_token"]

        # Get me
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "testuser"
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/api/test_auth.py -v`
Expected: FAIL

**Step 3: Create auth API**

Create `/Users/uc/Documents/AlphaMate/backend/app/api/auth.py`:

```python
"""Authentication API endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services.auth import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


# Request/Response schemas
class UserRegister(BaseModel):
    """User registration request."""
    username: str
    email: EmailStr
    password: str
    full_name: str | None = None


class UserResponse(BaseModel):
    """User response (no password)."""
    id: int
    username: str
    email: str
    full_name: str | None
    is_active: bool
    initial_capital: float
    cash: float
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """Token response after login."""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserRegister,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Register a new user.

    Args:
        user_data: Registration data
        db: Database session

    Returns:
        Created user object

    Raises:
        HTTPException: If username or email already exists
    """
    # Check if username exists
    result = await db.execute(
        select(User).where(User.username == user_data.username)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )

    # Check if email exists
    result = await db.execute(
        select(User).where(User.email == user_data.email)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # Create user
    user = User(
        username=user_data.username,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        full_name=user_data.full_name,
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)

    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Login and get access token.

    Args:
        form_data: OAuth2 form with username and password
        db: Database session

    Returns:
        Access token and user info

    Raises:
        HTTPException: If credentials are invalid
    """
    # Find user
    result = await db.execute(
        select(User).where(User.username == form_data.username)
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )

    # Update last login
    user.last_login = datetime.now(timezone.utc)
    await db.commit()

    # Create token
    access_token = create_access_token({
        "sub": user.username,
        "user_id": user.id,
    })

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user,
    }


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current authenticated user.

    Args:
        current_user: Current user from JWT

    Returns:
        Current user object
    """
    return current_user


@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_user),
) -> dict:
    """Logout current user.

    Note: JWT tokens are stateless, so logout is client-side.
    This endpoint exists for future session invalidation.

    Returns:
        Success message
    """
    return {"message": "Successfully logged out"}
```

**Step 4: Update api/__init__.py**

Add to `/Users/uc/Documents/AlphaMate/backend/app/api/__init__.py`:

```python
from app.api import auth
```

**Step 5: Register auth router in main.py**

Add to `/Users/uc/Documents/AlphaMate/backend/app/main.py` after other router imports:

```python
from app.api import auth
# ...
app.include_router(auth.router)
```

**Step 6: Run test to verify it passes**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/api/test_auth.py -v`
Expected: PASS

**Step 7: Commit**

```bash
git add backend/app/api/auth.py backend/app/api/__init__.py backend/app/main.py backend/tests/api/test_auth.py
git commit -m "feat: add auth API endpoints (register, login, me)"
```

---

## Phase 2: Watchlist API

### Task 11: Create Watchlist API Endpoints

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/backend/app/api/watchlist.py`
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/api/__init__.py`
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/main.py`

**Step 1: Write test for watchlist endpoints**

Create: `/Users/uc/Documents/AlphaMate/backend/tests/api/test_watchlist.py`

```python
"""Tests for watchlist API endpoints."""
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import get_engine, Base


@pytest.fixture(autouse=True)
async def setup_db():
    """Setup test database."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def auth_headers():
    """Get auth headers for a test user."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Register
        await client.post("/api/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123"
        })

        # Login
        login_resp = await client.post("/api/auth/login", data={
            "username": "testuser",
            "password": "password123"
        })
        token = login_resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_add_to_watchlist(auth_headers):
    """POST /api/watchlist should add stock to watchlist."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/watchlist",
            json={"ticker": "000001.SZ"},
            headers=auth_headers
        )
        assert response.status_code == 201
        data = response.json()
        assert data["ticker"] == "000001.SZ"


@pytest.mark.asyncio
async def test_get_watchlist(auth_headers):
    """GET /api/watchlist should return user's watchlist."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Add stock first
        await client.post(
            "/api/watchlist",
            json={"ticker": "000001.SZ"},
            headers=auth_headers
        )

        response = await client.get("/api/watchlist", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["ticker"] == "000001.SZ"


@pytest.mark.asyncio
async def test_remove_from_watchlist(auth_headers):
    """DELETE /api/watchlist/{ticker} should remove stock."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        # Add stock first
        await client.post(
            "/api/watchlist",
            json={"ticker": "000001.SZ"},
            headers=auth_headers
        )

        # Remove
        response = await client.delete(
            "/api/watchlist/000001.SZ",
            headers=auth_headers
        )
        assert response.status_code == 200

        # Verify removed
        list_resp = await client.get("/api/watchlist", headers=auth_headers)
        assert len(list_resp.json()["items"]) == 0
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/api/test_watchlist.py -v`
Expected: FAIL

**Step 3: Create watchlist API**

Create `/Users/uc/Documents/AlphaMate/backend/app/api/watchlist.py`:

```python
"""Watchlist API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.models.watchlist import Watchlist
from app.api.state import quote_service

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


# Request/Response schemas
class WatchlistAddRequest(BaseModel):
    """Request to add stock to watchlist."""
    ticker: str
    notes: str | None = None


class WatchlistUpdateRequest(BaseModel):
    """Request to update watchlist item."""
    notes: str | None = None
    alert_enabled: bool | None = None
    alert_price_upper: float | None = None
    alert_price_lower: float | None = None


class WatchlistItemResponse(BaseModel):
    """Watchlist item response."""
    id: int
    ticker: str
    name: str | None
    notes: str | None
    alert_enabled: bool
    alert_price_upper: float | None
    alert_price_lower: float | None
    # Live quote data (optional)
    price: float | None = None
    change_pct: float | None = None

    class Config:
        from_attributes = True


class WatchlistResponse(BaseModel):
    """Watchlist response."""
    items: list[WatchlistItemResponse]
    total: int


@router.get("", response_model=WatchlistResponse)
async def get_watchlist(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get current user's watchlist with live quotes.

    Returns:
        Watchlist items with live price data
    """
    result = await db.execute(
        select(Watchlist)
        .where(Watchlist.user_id == current_user.id)
        .order_by(Watchlist.created_at.desc())
    )
    items = result.scalars().all()

    # Fetch live quotes for all tickers
    response_items = []
    for item in items:
        item_dict = {
            "id": item.id,
            "ticker": item.ticker,
            "name": item.name,
            "notes": item.notes,
            "alert_enabled": item.alert_enabled,
            "alert_price_upper": item.alert_price_upper,
            "alert_price_lower": item.alert_price_lower,
            "price": None,
            "change_pct": None,
        }

        # Try to get live quote
        try:
            quote = await quote_service.get_quote(item.ticker)
            if quote:
                item_dict["price"] = quote.get("price")
                item_dict["change_pct"] = quote.get("change_pct")
                if not item.name and quote.get("name"):
                    # Update name if not set
                    item.name = quote.get("name")
                    item_dict["name"] = quote.get("name")
        except Exception:
            pass  # Quote fetch failed, use cached/null values

        response_items.append(item_dict)

    await db.commit()  # Commit any name updates

    return {
        "items": response_items,
        "total": len(response_items),
    }


@router.post("", response_model=WatchlistItemResponse, status_code=status.HTTP_201_CREATED)
async def add_to_watchlist(
    request: WatchlistAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Add a stock to user's watchlist.

    Args:
        request: Stock ticker to add
        current_user: Current authenticated user
        db: Database session

    Returns:
        Created watchlist item

    Raises:
        HTTPException: If stock already in watchlist
    """
    # Check if already in watchlist
    result = await db.execute(
        select(Watchlist).where(
            Watchlist.user_id == current_user.id,
            Watchlist.ticker == request.ticker
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Stock {request.ticker} already in watchlist"
        )

    # Get stock info from quote service
    name = None
    price = None
    change_pct = None
    try:
        quote = await quote_service.get_quote(request.ticker)
        if quote:
            name = quote.get("name")
            price = quote.get("price")
            change_pct = quote.get("change_pct")
    except Exception:
        pass  # Quote fetch failed, proceed without name

    # Determine market_id from ticker suffix
    market_id = "cn_a_share"  # Default for A-shares

    # Create watchlist item
    item = Watchlist(
        user_id=current_user.id,
        market_id=market_id,
        ticker=request.ticker,
        name=name,
        notes=request.notes,
    )

    db.add(item)
    await db.commit()
    await db.refresh(item)

    return {
        "id": item.id,
        "ticker": item.ticker,
        "name": item.name,
        "notes": item.notes,
        "alert_enabled": item.alert_enabled,
        "alert_price_upper": item.alert_price_upper,
        "alert_price_lower": item.alert_price_lower,
        "price": price,
        "change_pct": change_pct,
    }


@router.delete("/{ticker}")
async def remove_from_watchlist(
    ticker: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Remove a stock from user's watchlist.

    Args:
        ticker: Stock ticker to remove
        current_user: Current authenticated user
        db: Database session

    Returns:
        Success message

    Raises:
        HTTPException: If stock not in watchlist
    """
    result = await db.execute(
        select(Watchlist).where(
            Watchlist.user_id == current_user.id,
            Watchlist.ticker == ticker
        )
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stock {ticker} not in watchlist"
        )

    await db.delete(item)
    await db.commit()

    return {"message": f"Removed {ticker} from watchlist"}


@router.put("/{ticker}", response_model=WatchlistItemResponse)
async def update_watchlist_item(
    ticker: str,
    request: WatchlistUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Update a watchlist item (notes, alerts).

    Args:
        ticker: Stock ticker to update
        request: Update data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Updated watchlist item
    """
    result = await db.execute(
        select(Watchlist).where(
            Watchlist.user_id == current_user.id,
            Watchlist.ticker == ticker
        )
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stock {ticker} not in watchlist"
        )

    # Update fields if provided
    if request.notes is not None:
        item.notes = request.notes
    if request.alert_enabled is not None:
        item.alert_enabled = request.alert_enabled
    if request.alert_price_upper is not None:
        item.alert_price_upper = request.alert_price_upper
    if request.alert_price_lower is not None:
        item.alert_price_lower = request.alert_price_lower

    await db.commit()
    await db.refresh(item)

    return {
        "id": item.id,
        "ticker": item.ticker,
        "name": item.name,
        "notes": item.notes,
        "alert_enabled": item.alert_enabled,
        "alert_price_upper": item.alert_price_upper,
        "alert_price_lower": item.alert_price_lower,
        "price": None,
        "change_pct": None,
    }
```

**Step 4: Register watchlist router in api/__init__.py and main.py**

Add imports and include_router similar to auth router.

**Step 5: Run test to verify it passes**

Run: `cd /Users/uc/Documents/AlphaMate/backend && .venv/bin/python -m pytest tests/api/test_watchlist.py -v`
Expected: PASS

**Step 6: Commit**

```bash
git add backend/app/api/watchlist.py backend/app/api/__init__.py backend/app/main.py backend/tests/api/test_watchlist.py
git commit -m "feat: add watchlist API endpoints"
```

---

## Phase 3: Refactor Existing APIs for Multi-User

### Task 12: Update Portfolio API with User Context

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/api/portfolio.py`

**Step 1: Read current portfolio.py**

**Step 2: Add user dependency to all endpoints**

Import and add `current_user: User = Depends(get_current_user)` to each endpoint.

For Phase 1 compatibility, make user optional with fallback to global simulator:

```python
from app.dependencies.auth import get_current_user_optional

@router.get("")
async def get_portfolio(
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    if current_user:
        # Query user-specific positions from DB
        # Calculate portfolio from DB data
        pass
    else:
        # Fallback to global simulator (Phase 1 compatibility)
        return simulator.get_portfolio_summary()
```

**Step 3: Test manually**

Run server and test with/without auth token.

**Step 4: Commit**

```bash
git add backend/app/api/portfolio.py
git commit -m "feat: add optional auth to portfolio API"
```

---

### Task 13: Update Trades API with User Context

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/api/trades.py`

Similar pattern to Task 12 - add optional user context.

---

### Task 14: Update Decisions API with User Context and Watchlist Integration

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/backend/app/api/decisions.py`

**Key change:** The analyze endpoint should use user's watchlist as stock pool:

```python
@router.post("/analyze")
async def analyze_stock(
    ticker: str | None = None,  # Optional, if None use watchlist
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # If no ticker specified, analyze all stocks in user's watchlist
    if ticker is None:
        result = await db.execute(
            select(Watchlist.ticker).where(Watchlist.user_id == current_user.id)
        )
        tickers = [row[0] for row in result.all()]
    else:
        tickers = [ticker]

    # Analyze each ticker...
```

---

## Phase 4: Frontend Authentication

### Task 15: Create Auth Store

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/frontend/src/stores/auth.ts`

```typescript
import { create } from "zustand";
import { persist } from "zustand/middleware";

interface User {
  id: number;
  username: string;
  email: string;
  full_name: string | null;
  initial_capital: number;
  cash: number;
}

interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  loading: boolean;
  error: string | null;

  login: (username: string, password: string) => Promise<void>;
  register: (data: RegisterData) => Promise<void>;
  logout: () => void;
  checkAuth: () => Promise<void>;
}

interface RegisterData {
  username: string;
  email: string;
  password: string;
  full_name?: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      token: null,
      isAuthenticated: false,
      loading: false,
      error: null,

      login: async (username: string, password: string) => {
        set({ loading: true, error: null });
        try {
          const formData = new URLSearchParams();
          formData.append("username", username);
          formData.append("password", password);

          const response = await fetch(`${API_BASE}/api/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: formData,
          });

          if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Login failed");
          }

          const data = await response.json();
          set({
            user: data.user,
            token: data.access_token,
            isAuthenticated: true,
            loading: false,
          });
        } catch (error) {
          set({
            loading: false,
            error: error instanceof Error ? error.message : "Login failed",
          });
          throw error;
        }
      },

      register: async (data: RegisterData) => {
        set({ loading: true, error: null });
        try {
          const response = await fetch(`${API_BASE}/api/auth/register`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data),
          });

          if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Registration failed");
          }

          // Auto-login after registration
          await get().login(data.username, data.password);
        } catch (error) {
          set({
            loading: false,
            error: error instanceof Error ? error.message : "Registration failed",
          });
          throw error;
        }
      },

      logout: () => {
        set({
          user: null,
          token: null,
          isAuthenticated: false,
          error: null,
        });
      },

      checkAuth: async () => {
        const token = get().token;
        if (!token) {
          set({ isAuthenticated: false });
          return;
        }

        try {
          const response = await fetch(`${API_BASE}/api/auth/me`, {
            headers: { Authorization: `Bearer ${token}` },
          });

          if (!response.ok) {
            get().logout();
            return;
          }

          const user = await response.json();
          set({ user, isAuthenticated: true });
        } catch {
          get().logout();
        }
      },
    }),
    {
      name: "alphamate-auth",
      partialize: (state) => ({ token: state.token }),
    }
  )
);
```

---

### Task 16: Update API Client with Auth Headers

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/frontend/src/lib/api.ts`

Add auth header to request function:

```typescript
import { useAuthStore } from "@/stores/auth";

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE}${endpoint}`;

  // Get token from store (non-reactive)
  const token = useAuthStore.getState().token;

  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
      ...options.headers,
    },
  });

  if (!response.ok) {
    if (response.status === 401) {
      // Token expired, logout
      useAuthStore.getState().logout();
    }
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `API Error: ${response.status}`);
  }

  return response.json();
}
```

---

### Task 17: Add Watchlist API Client Functions

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/frontend/src/lib/api.ts`

Add at the end:

```typescript
// ============ Watchlist API ============

export interface WatchlistItem {
  id: number;
  ticker: string;
  name: string | null;
  notes: string | null;
  alert_enabled: boolean;
  alert_price_upper: number | null;
  alert_price_lower: number | null;
  price: number | null;
  change_pct: number | null;
}

export interface WatchlistResponse {
  items: WatchlistItem[];
  total: number;
}

export async function getWatchlist(): Promise<WatchlistResponse> {
  return request<WatchlistResponse>("/api/watchlist");
}

export async function addToWatchlist(ticker: string, notes?: string): Promise<WatchlistItem> {
  return request<WatchlistItem>("/api/watchlist", {
    method: "POST",
    body: JSON.stringify({ ticker, notes }),
  });
}

export async function removeFromWatchlist(ticker: string): Promise<void> {
  await request(`/api/watchlist/${ticker}`, { method: "DELETE" });
}

export async function updateWatchlistItem(
  ticker: string,
  updates: {
    notes?: string;
    alert_enabled?: boolean;
    alert_price_upper?: number;
    alert_price_lower?: number;
  }
): Promise<WatchlistItem> {
  return request<WatchlistItem>(`/api/watchlist/${ticker}`, {
    method: "PUT",
    body: JSON.stringify(updates),
  });
}
```

---

### Task 18: Create Watchlist Store

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/frontend/src/stores/watchlist.ts`

```typescript
import { create } from "zustand";
import {
  getWatchlist,
  addToWatchlist,
  removeFromWatchlist,
  updateWatchlistItem,
  WatchlistItem,
} from "@/lib/api";

interface WatchlistState {
  items: WatchlistItem[];
  loading: boolean;
  error: string | null;

  fetchWatchlist: () => Promise<void>;
  addStock: (ticker: string, notes?: string) => Promise<void>;
  removeStock: (ticker: string) => Promise<void>;
  updateStock: (ticker: string, updates: Partial<WatchlistItem>) => Promise<void>;
}

export const useWatchlistStore = create<WatchlistState>((set, get) => ({
  items: [],
  loading: false,
  error: null,

  fetchWatchlist: async () => {
    set({ loading: true, error: null });
    try {
      const response = await getWatchlist();
      set({ items: response.items, loading: false });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "Failed to fetch watchlist",
      });
    }
  },

  addStock: async (ticker: string, notes?: string) => {
    set({ loading: true, error: null });
    try {
      const item = await addToWatchlist(ticker, notes);
      set((state) => ({
        items: [item, ...state.items],
        loading: false,
      }));
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "Failed to add stock",
      });
      throw error;
    }
  },

  removeStock: async (ticker: string) => {
    set({ loading: true, error: null });
    try {
      await removeFromWatchlist(ticker);
      set((state) => ({
        items: state.items.filter((item) => item.ticker !== ticker),
        loading: false,
      }));
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "Failed to remove stock",
      });
      throw error;
    }
  },

  updateStock: async (ticker: string, updates: Partial<WatchlistItem>) => {
    try {
      const item = await updateWatchlistItem(ticker, updates);
      set((state) => ({
        items: state.items.map((i) => (i.ticker === ticker ? item : i)),
      }));
    } catch (error) {
      set({
        error: error instanceof Error ? error.message : "Failed to update stock",
      });
      throw error;
    }
  },
}));
```

---

### Task 19: Create Login Page

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/frontend/src/app/login/page.tsx`

```typescript
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuthStore } from "@/stores/auth";

export default function LoginPage() {
  const router = useRouter();
  const { login, loading, error } = useAuthStore();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await login(username, password);
      router.push("/");
    } catch {
      // Error is handled by store
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-900">
      <div className="bg-gray-800 p-8 rounded-lg shadow-lg w-full max-w-md">
        <h1 className="text-2xl font-bold text-white mb-6 text-center">
          登录 AlphaMate
        </h1>

        {error && (
          <div className="bg-red-900/50 border border-red-500 text-red-300 px-4 py-3 rounded mb-4">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-gray-300 mb-2">用户名</label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded text-white focus:outline-none focus:border-blue-500"
              required
            />
          </div>

          <div>
            <label className="block text-gray-300 mb-2">密码</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded text-white focus:outline-none focus:border-blue-500"
              required
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white rounded font-medium transition"
          >
            {loading ? "登录中..." : "登录"}
          </button>
        </form>

        <p className="mt-4 text-center text-gray-400">
          没有账号？{" "}
          <Link href="/register" className="text-blue-400 hover:underline">
            注册
          </Link>
        </p>
      </div>
    </div>
  );
}
```

---

### Task 20: Create Register Page

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/frontend/src/app/register/page.tsx`

Similar structure to login page with additional fields (email, full_name, confirm password).

---

### Task 21: Create Watchlist Panel Component

**Files:**
- Create: `/Users/uc/Documents/AlphaMate/frontend/src/components/ui/WatchlistPanel.tsx`

```typescript
"use client";

import { useEffect, useState } from "react";
import { useWatchlistStore } from "@/stores/watchlist";
import { useAuthStore } from "@/stores/auth";

export function WatchlistPanel() {
  const { isAuthenticated } = useAuthStore();
  const { items, loading, fetchWatchlist, addStock, removeStock } = useWatchlistStore();
  const [newTicker, setNewTicker] = useState("");
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    if (isAuthenticated) {
      fetchWatchlist();
    }
  }, [isAuthenticated, fetchWatchlist]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTicker.trim()) return;

    setAdding(true);
    try {
      await addStock(newTicker.trim().toUpperCase());
      setNewTicker("");
    } catch {
      // Error handled by store
    } finally {
      setAdding(false);
    }
  };

  if (!isAuthenticated) {
    return (
      <div className="bg-gray-800 rounded-lg p-4">
        <h3 className="text-lg font-medium text-white mb-2">自选股</h3>
        <p className="text-gray-400 text-sm">请登录查看自选股</p>
      </div>
    );
  }

  return (
    <div className="bg-gray-800 rounded-lg p-4">
      <h3 className="text-lg font-medium text-white mb-4">自选股</h3>

      {/* Add stock form */}
      <form onSubmit={handleAdd} className="flex gap-2 mb-4">
        <input
          type="text"
          value={newTicker}
          onChange={(e) => setNewTicker(e.target.value)}
          placeholder="输入股票代码 (如 000001.SZ)"
          className="flex-1 px-3 py-2 bg-gray-700 border border-gray-600 rounded text-white text-sm focus:outline-none focus:border-blue-500"
        />
        <button
          type="submit"
          disabled={adding}
          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white rounded text-sm"
        >
          {adding ? "..." : "添加"}
        </button>
      </form>

      {/* Watchlist items */}
      {loading ? (
        <p className="text-gray-400 text-sm">加载中...</p>
      ) : items.length === 0 ? (
        <p className="text-gray-400 text-sm">暂无自选股</p>
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <div
              key={item.ticker}
              className="flex items-center justify-between p-2 bg-gray-700/50 rounded"
            >
              <div>
                <div className="text-white font-medium">{item.ticker}</div>
                {item.name && (
                  <div className="text-gray-400 text-xs">{item.name}</div>
                )}
              </div>
              <div className="flex items-center gap-3">
                {item.price !== null && (
                  <div className="text-right">
                    <div className="text-white">{item.price.toFixed(2)}</div>
                    <div
                      className={`text-xs ${
                        (item.change_pct ?? 0) >= 0
                          ? "text-red-400"
                          : "text-green-400"
                      }`}
                    >
                      {(item.change_pct ?? 0) >= 0 ? "+" : ""}
                      {(item.change_pct ?? 0).toFixed(2)}%
                    </div>
                  </div>
                )}
                <button
                  onClick={() => removeStock(item.ticker)}
                  className="text-gray-400 hover:text-red-400 text-sm"
                >
                  删除
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

---

### Task 22: Update Layout with Auth UI

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/frontend/src/app/layout.tsx`

Add login/logout buttons and user info to header.

---

### Task 23: Add Watchlist to Dashboard

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/frontend/src/app/page.tsx`

Import and add `<WatchlistPanel />` component to dashboard grid.

---

## Phase 5: Update API Documentation

### Task 24: Update API.md

**Files:**
- Modify: `/Users/uc/Documents/AlphaMate/docs/API.md`

Add documentation for:
- Auth endpoints (/api/auth/register, /api/auth/login, /api/auth/me, /api/auth/logout)
- Watchlist endpoints (/api/watchlist, /api/watchlist/{ticker})
- Authentication header requirements for protected endpoints

---

## Summary

This plan adds:
1. **User Model** - username, email, password, trading settings
2. **Watchlist Model** - user's watched stocks with alerts
3. **Auth Service** - JWT tokens, password hashing
4. **Auth API** - register, login, logout, me endpoints
5. **Watchlist API** - CRUD for user's stock list
6. **Frontend Auth** - login/register pages, auth store, protected routes
7. **Frontend Watchlist** - watchlist panel, stock add/remove
8. **API Integration** - all APIs updated with optional user context

Key architectural decisions:
- Phase 1 compatibility maintained via optional auth
- JWT stored in localStorage with Zustand persist
- Watchlist stocks automatically become AI decision candidates
- User cash and positions tracked per-user in database
