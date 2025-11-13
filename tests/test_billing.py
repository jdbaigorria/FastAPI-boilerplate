"""
Tests for billing extension.

Tests the usage-based billing service, credit management, and quota checking.
"""
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4
from decimal import Decimal

import pytest
from fastapi import HTTPException

from src.app.extensions.billing.services.billing import (
    UsageBasedBillingService,
    InsufficientCreditsError,
)
from src.app.extensions.billing.enums import UsageUnit, BillingType
from src.app.extensions.billing.models import (
    BillingPlan,
    TenantQuota,
    TenantBillingConfig,
)


@pytest.fixture
def mock_billing_db():
    """Mock database session for billing tests."""
    db = AsyncMock()

    # Mock execute method
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.add = Mock()

    return db


@pytest.fixture
def sample_billing_plan():
    """Sample billing plan for testing."""
    return BillingPlan(
        id=uuid4(),
        name="Survey Plan",
        description="Pay per survey",
        billing_type=BillingType.USAGE_BASED,
        unit_type=UsageUnit.SURVEY,
        price_per_unit=0.50,
        is_active=True,
    )


@pytest.fixture
def sample_tenant_quota():
    """Sample tenant quota for testing."""
    return TenantQuota(
        id=uuid4(),
        tenant_id=1,
        prepaid_credits=100.0,
        current_usage=0,
    )


@pytest.fixture
def sample_billing_config():
    """Sample billing config for testing."""
    return TenantBillingConfig(
        id=uuid4(),
        tenant_id=1,
        billing_type=BillingType.USAGE_BASED,
        currency="USD",
        provider_config={
            "stripe": {
                "api_key": "sk_test_123",
                "customer_id": "cus_123"
            }
        },
    )


class TestUsageBasedBillingService:
    """Tests for UsageBasedBillingService."""

    @pytest.mark.asyncio
    async def test_check_quota_sufficient_credits(
        self,
        mock_billing_db,
        sample_billing_plan,
        sample_tenant_quota
    ):
        """Test check_quota returns True when sufficient credits available."""
        # Setup mocks
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = sample_billing_plan
        mock_billing_db.execute.side_effect = [
            mock_result,  # For get_usage_plan
            Mock(scalar_one_or_none=lambda: sample_tenant_quota),  # For get_quota
        ]

        # Create service
        service = UsageBasedBillingService(mock_billing_db)

        # Test
        can_use = await service.check_quota(
            tenant_id=1,
            unit_type=UsageUnit.SURVEY,
            quantity=1
        )

        # Assert
        assert can_use is True

    @pytest.mark.asyncio
    async def test_check_quota_insufficient_credits(
        self,
        mock_billing_db,
        sample_billing_plan,
    ):
        """Test check_quota returns False when insufficient credits."""
        # Create quota with low balance
        low_quota = TenantQuota(
            id=uuid4(),
            tenant_id=1,
            prepaid_credits=0.25,  # Less than 0.50 required
            current_usage=0,
        )

        # Setup mocks
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = sample_billing_plan
        mock_billing_db.execute.side_effect = [
            mock_result,  # For get_usage_plan
            Mock(scalar_one_or_none=lambda: low_quota),  # For get_quota
        ]

        # Create service
        service = UsageBasedBillingService(mock_billing_db)

        # Test
        can_use = await service.check_quota(
            tenant_id=1,
            unit_type=UsageUnit.SURVEY,
            quantity=1
        )

        # Assert
        assert can_use is False

    @pytest.mark.asyncio
    async def test_record_usage_success(
        self,
        mock_billing_db,
        sample_billing_plan,
        sample_tenant_quota,
    ):
        """Test record_usage successfully records and deducts credits."""
        # Setup mocks
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = sample_billing_plan
        mock_billing_db.execute.side_effect = [
            mock_result,  # For get_usage_plan
            Mock(scalar_one_or_none=lambda: sample_tenant_quota),  # For get_quota
        ]

        # Create service
        service = UsageBasedBillingService(mock_billing_db)

        # Test
        result = await service.record_usage(
            tenant_id=1,
            user_id=1,
            unit_type=UsageUnit.SURVEY,
            quantity=1,
            resource_id=uuid4(),
            metadata={"test": "data"}
        )

        # Assert
        assert result is True
        assert sample_tenant_quota.prepaid_credits == 99.50  # 100 - 0.50
        assert sample_tenant_quota.current_usage == 1
        mock_billing_db.add.assert_called_once()
        mock_billing_db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_record_usage_insufficient_credits_raises_error(
        self,
        mock_billing_db,
        sample_billing_plan,
    ):
        """Test record_usage raises InsufficientCreditsError when no credits."""
        # Create quota with insufficient credits
        low_quota = TenantQuota(
            id=uuid4(),
            tenant_id=1,
            prepaid_credits=0.25,
            current_usage=0,
        )

        # Setup mocks
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = sample_billing_plan
        mock_billing_db.execute.side_effect = [
            mock_result,  # For get_usage_plan
            Mock(scalar_one_or_none=lambda: low_quota),  # For get_quota
        ]

        # Create service
        service = UsageBasedBillingService(mock_billing_db)

        # Test - should raise InsufficientCreditsError
        with pytest.raises(InsufficientCreditsError) as exc_info:
            await service.record_usage(
                tenant_id=1,
                user_id=1,
                unit_type=UsageUnit.SURVEY,
                quantity=1,
            )

        # Assert
        assert exc_info.value.status_code == 402
        assert "Insufficient credits" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_add_credits(
        self,
        mock_billing_db,
        sample_tenant_quota,
    ):
        """Test add_credits successfully adds credits to quota."""
        # Setup mocks
        mock_billing_db.execute.return_value = Mock(
            scalar_one_or_none=lambda: sample_tenant_quota
        )

        # Create service
        service = UsageBasedBillingService(mock_billing_db)

        # Test
        result = await service.add_credits(
            tenant_id=1,
            amount=50.0,
            payment_id="pay_123",
            provider="stripe"
        )

        # Assert
        assert result is True
        assert sample_tenant_quota.prepaid_credits == 150.0  # 100 + 50
        mock_billing_db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_current_status(
        self,
        mock_billing_db,
        sample_tenant_quota,
    ):
        """Test get_current_status returns correct status information."""
        # Setup mocks
        mock_billing_db.execute.side_effect = [
            Mock(scalar_one_or_none=lambda: sample_tenant_quota),  # For get_quota
            Mock(scalars=lambda: Mock(all=lambda: [])),  # For get_recent_usage
        ]

        # Create service
        service = UsageBasedBillingService(mock_billing_db)

        # Test
        status = await service.get_current_status(tenant_id=1)

        # Assert
        assert status["billing_type"] == "usage_based"
        assert status["available_credits"] == 100.0
        assert status["current_usage"] == 0
        assert isinstance(status["recent_usage"], list)


class TestBillingRouter:
    """Tests for billing router endpoints."""

    def test_get_credits_endpoint(self, client, current_user_dict):
        """Test GET /api/v1/billing/credits endpoint."""
        # This test would require setting up the full app with database
        # For now, we'll skip it and focus on service tests
        # TODO: Implement integration tests
        pass

    def test_buy_credits_endpoint(self, client, current_user_dict):
        """Test POST /api/v1/billing/credits/buy endpoint."""
        # TODO: Implement integration tests
        pass


# Additional tests for edge cases

@pytest.mark.asyncio
async def test_record_usage_multiple_quantities(mock_billing_db):
    """Test recording usage with quantity > 1."""
    # Setup
    plan = BillingPlan(
        id=uuid4(),
        name="API Call Plan",
        billing_type=BillingType.USAGE_BASED,
        unit_type=UsageUnit.API_CALL,
        price_per_unit=0.01,
        is_active=True,
    )

    quota = TenantQuota(
        id=uuid4(),
        tenant_id=1,
        prepaid_credits=10.0,
        current_usage=0,
    )

    mock_result = Mock()
    mock_result.scalar_one_or_none.return_value = plan
    mock_billing_db.execute.side_effect = [
        mock_result,
        Mock(scalar_one_or_none=lambda: quota),
    ]

    # Create service
    service = UsageBasedBillingService(mock_billing_db)

    # Test - record 100 API calls
    result = await service.record_usage(
        tenant_id=1,
        user_id=1,
        unit_type=UsageUnit.API_CALL,
        quantity=100,
    )

    # Assert
    assert result is True
    assert quota.prepaid_credits == 9.0  # 10 - (100 * 0.01)
    assert quota.current_usage == 100
