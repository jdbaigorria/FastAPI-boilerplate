# Multi-tenancy Extension

> **Extensión opcional** para agregar multi-tenancy a tu aplicación SaaS.

Esta extensión es **completamente opcional** y no modifica archivos del core del boilerplate. Solo agrega nuevas funcionalidades que puedes usar cuando las necesites.

## 🎯 ¿Qué es Multi-tenancy?

Multi-tenancy permite que una única instancia de tu aplicación sirva a múltiples organizaciones (tenants/inquilinos), manteniendo sus datos completamente aislados.

**Casos de uso:**
- 🏢 SaaS B2B donde cada cliente es un tenant
- 🏪 Plataformas multi-tienda
- 🏫 Sistemas educativos con múltiples instituciones
- 🏥 Aplicaciones médicas con diferentes clínicas

## ✨ Características

- ✅ **Completamente opcional**: Si no la usas, no afecta al boilerplate
- ✅ **No invasiva**: No modifica archivos del core original
- ✅ **Fácil de activar**: Solo agrega el middleware
- ✅ **Flexible**: Solo los modelos que quieras tienen aislamiento por tenant
- ✅ **Type-safe**: Totalmente tipado con type hints de Python

## 📦 Instalación

### Paso 1: Crear la migración de base de datos

```bash
# Crear nueva revisión de Alembic
alembic revision -m "add tenants table"
```

Esto creará un archivo en `src/migrations/versions/`. Edita ese archivo y agrega:

```python
"""add tenants table

Revision ID: xxxxxxxxxxxx
Revises: yyyyyyyyyyyy
Create Date: 2024-01-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'xxxxxxxxxxxx'
down_revision: Union[str, None] = 'yyyyyyyyyyyy'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create tenants table
    op.create_table(
        'tenants',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('slug', sa.String(length=100), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug')
    )
    op.create_index('ix_tenants_slug', 'tenants', ['slug'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_tenants_slug', table_name='tenants')
    op.drop_table('tenants')
```

Luego aplica la migración:

```bash
alembic upgrade head
```

### Paso 2: Activar el middleware (OPCIONAL)

Si tienes un archivo `main_extended.py`, agrega el middleware ahí:

```python
from fastapi import FastAPI
from app.extensions.multi_tenancy.middleware import TenantMiddleware

app = FastAPI()

# Activar multi-tenancy
app.add_middleware(TenantMiddleware)
```

O en `src/app/main.py` si prefieres (aunque se recomienda usar un archivo extendido):

```python
from app.extensions.multi_tenancy.middleware import TenantMiddleware

# Después de crear la app
app.add_middleware(TenantMiddleware)
```

¡Listo! La extensión está activada. 🎉

## 🚀 Uso

### 1. Agregar tenant_id a tus modelos

Solo agrega `TenantMixin` a los modelos que necesitan aislamiento por tenant:

```python
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.database import Base
from app.extensions.multi_tenancy.models import TenantMixin


class Question(Base, TenantMixin):
    """Modelo con aislamiento por tenant"""
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, init=False)
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(String)

    # tenant_id se agrega automáticamente por TenantMixin ✨
```

**Modelos sin TenantMixin funcionan normalmente** (compartidos entre todos los tenants).

### 2. Crear la migración para tu modelo

```bash
alembic revision --autogenerate -m "add questions table"
alembic upgrade head
```

### 3. Usar en endpoints

```python
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.database import async_get_db
from app.extensions.multi_tenancy.dependencies import get_current_tenant_id
from .models import Question

router = APIRouter()


@router.get("/questions")
async def get_questions(
    tenant_id: UUID = Depends(get_current_tenant_id),  # 👈 Obtener tenant actual
    db: AsyncSession = Depends(async_get_db)
):
    """Obtener preguntas del tenant actual"""
    result = await db.execute(
        select(Question).where(Question.tenant_id == tenant_id)
    )
    return result.scalars().all()


@router.post("/questions")
async def create_question(
    title: str,
    content: str,
    tenant_id: UUID = Depends(get_current_tenant_id),  # 👈 Obtener tenant actual
    db: AsyncSession = Depends(async_get_db)
):
    """Crear pregunta para el tenant actual"""
    question = Question(
        title=title,
        content=content,
        tenant_id=tenant_id  # 👈 Asignar al tenant
    )
    db.add(question)
    await db.commit()
    await db.refresh(question)
    return question
```

### 4. Hacer requests con el header X-Tenant-ID

```bash
# Crear un tenant primero (necesitarías crear este endpoint)
curl -X POST http://localhost:8000/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Acme Corporation",
    "slug": "acme-corp"
  }'

# Usar el tenant_id en requests
curl -H "X-Tenant-ID: 123e4567-e89b-12d3-a456-426614174000" \
     http://localhost:8000/api/v1/questions
```

## 📝 Crear endpoints para gestionar tenants

Aquí hay un ejemplo de cómo crear endpoints CRUD para tenants:

```python
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.database import async_get_db
from app.extensions.multi_tenancy import (
    TenantCreate,
    TenantUpdate,
    TenantResponse,
    tenant_repository
)

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.post("/", response_model=TenantResponse, status_code=201)
async def create_tenant(
    tenant_data: TenantCreate,
    db: AsyncSession = Depends(async_get_db)
):
    """Crear un nuevo tenant"""
    # Verificar que el slug no exista
    existing = await tenant_repository.get_by_slug(db, tenant_data.slug)
    if existing:
        raise HTTPException(status_code=400, detail="Slug already exists")

    tenant = await tenant_repository.create(db, tenant_data)
    return tenant


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: UUID,
    db: AsyncSession = Depends(async_get_db)
):
    """Obtener un tenant por ID"""
    tenant = await tenant_repository.get_by_id(db, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenant


@router.get("/", response_model=list[TenantResponse])
async def list_tenants(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(async_get_db)
):
    """Listar todos los tenants"""
    tenants = await tenant_repository.get_all(db, skip=skip, limit=limit)
    return tenants


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: UUID,
    tenant_update: TenantUpdate,
    db: AsyncSession = Depends(async_get_db)
):
    """Actualizar un tenant"""
    tenant = await tenant_repository.update(db, tenant_id, tenant_update)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenant


@router.delete("/{tenant_id}", status_code=204)
async def deactivate_tenant(
    tenant_id: UUID,
    db: AsyncSession = Depends(async_get_db)
):
    """Desactivar un tenant (soft delete)"""
    success = await tenant_repository.deactivate(db, tenant_id)
    if not success:
        raise HTTPException(status_code=404, detail="Tenant not found")
```

## 🔒 Rutas públicas (sin tenant requerido)

Las siguientes rutas **NO requieren** el header `X-Tenant-ID`:

- `/docs` - Documentación Swagger
- `/redoc` - Documentación ReDoc
- `/openapi.json` - Especificación OpenAPI
- `/health` - Health check
- `/api/v1/auth/*` - Todos los endpoints de autenticación

Todas las demás rutas **requieren** el header.

## 🔧 Personalización

### Agregar más rutas públicas

Edita `src/app/extensions/multi_tenancy/middleware.py`:

```python
class TenantMiddleware(BaseHTTPMiddleware):
    PUBLIC_PATHS = [
        "/docs",
        "/redoc",
        "/openapi.json",
        "/health",
        "/public-endpoint",  # 👈 Agregar aquí
    ]

    PUBLIC_PREFIXES = [
        "/api/v1/auth",
        "/api/v1/public",  # 👈 O agregar prefijo
    ]
```

### Relacionar usuarios con tenants

Si quieres que cada usuario pertenezca a un tenant, puedes crear una migración para agregar `tenant_id` a la tabla `user`:

```python
def upgrade() -> None:
    # Agregar tenant_id a users
    op.add_column('user', sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key('fk_user_tenant', 'user', 'tenants', ['tenant_id'], ['id'])
    op.create_index('ix_user_tenant_id', 'user', ['tenant_id'])


def downgrade() -> None:
    op.drop_index('ix_user_tenant_id', table_name='user')
    op.drop_constraint('fk_user_tenant', 'user', type_='foreignkey')
    op.drop_column('user', 'tenant_id')
```

## 🧪 Testing

```python
import uuid
from httpx import AsyncClient
import pytest


@pytest.mark.asyncio
async def test_tenant_isolation(client: AsyncClient, db_session):
    """Verificar que los datos están aislados por tenant"""
    # Crear dos tenants
    tenant1_id = uuid.uuid4()
    tenant2_id = uuid.uuid4()

    # Crear pregunta para tenant 1
    response = await client.post(
        "/api/v1/questions",
        json={"title": "Question 1", "content": "Content 1"},
        headers={"X-Tenant-ID": str(tenant1_id)}
    )
    assert response.status_code == 201

    # Tenant 2 no debería ver la pregunta de tenant 1
    response = await client.get(
        "/api/v1/questions",
        headers={"X-Tenant-ID": str(tenant2_id)}
    )
    assert response.status_code == 200
    assert len(response.json()) == 0  # ✅ Aislamiento correcto

    # Tenant 1 sí debería ver su pregunta
    response = await client.get(
        "/api/v1/questions",
        headers={"X-Tenant-ID": str(tenant1_id)}
    )
    assert response.status_code == 200
    assert len(response.json()) == 1  # ✅ Su pregunta está ahí


@pytest.mark.asyncio
async def test_missing_tenant_header(client: AsyncClient):
    """Verificar que falta el header retorna 400"""
    response = await client.get("/api/v1/questions")
    assert response.status_code == 400
    assert "X-Tenant-ID" in response.json()["detail"]


@pytest.mark.asyncio
async def test_public_routes_work_without_tenant(client: AsyncClient):
    """Verificar que rutas públicas funcionan sin header"""
    response = await client.get("/health")
    assert response.status_code == 200

    response = await client.get("/docs")
    assert response.status_code == 200
```

## ❓ Preguntas Frecuentes

### ¿Puedo desactivar multi-tenancy después de activarlo?

Sí, simplemente remueve el middleware de tu `main.py`. Los datos seguirán en la base de datos pero no se validará el tenant.

### ¿Qué pasa con los modelos que ya existen?

Los modelos sin `TenantMixin` funcionan normalmente. Solo los que agregues el mixin tendrán aislamiento por tenant.

### ¿Cómo manejo usuarios que pertenecen a múltiples tenants?

Puedes crear una tabla intermedia `user_tenants` con una relación many-to-many. Este caso de uso está fuera del scope de esta extensión básica.

### ¿Es seguro usar el header para identificar el tenant?

En producción, deberías validar que el usuario autenticado tiene acceso al tenant especificado en el header. Puedes agregar esta validación en el middleware o crear un dependency adicional.

## 📚 Estructura de archivos

```
src/app/extensions/multi_tenancy/
├── __init__.py           # Exports públicos
├── models.py            # Tenant y TenantMixin
├── middleware.py        # TenantMiddleware
├── dependencies.py      # get_current_tenant_id
├── schemas.py           # DTOs de Pydantic
├── repository.py        # CRUD operations
└── README.md           # Esta documentación
```

## 🤝 Contribuir

Esta es una extensión opcional del boilerplate. Si encuentras bugs o tienes mejoras:

1. No modifiques archivos del core original
2. Todas las modificaciones deben ir en `src/app/extensions/multi_tenancy/`
3. Mantén la extensión completamente opcional

## 📄 Licencia

Misma licencia que el boilerplate base.
