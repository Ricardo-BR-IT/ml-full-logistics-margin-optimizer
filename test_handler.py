import pytest
from decimal import Decimal
from handler import execute_action, handle_webhook

def test_calculate_net_margin_success():
    """Test primary margin calculation with standard payload."""
    payload = {
        "sale_price": 129.9,
        "fulfillment_fee": 14.5,
        "tax_regime": "simples_nacional",
        "is_free_shipping_enabled": True
    }
    result = execute_action("calculate_net_margin_per_sku", payload, {})
    
    assert result["status"] == "success"
    data = result["data"]
    # Fee: 129.9 * 0.19 = 24.681 -> 24.68
    # Tax: 129.9 * 0.06 = 7.794 -> 7.79
    # Net: 129.9 - 24.68 - 7.79 - 14.5 = 82.93
    assert data["breakdown"]["fee"] == 24.68
    assert data["breakdown"]["tax"] == 7.79
    assert data["net_margin"] == 82.93
    assert data["margin_pct"] == 63.84

def test_secondary_actions_edge_cases():
    """Test audit sync and repricing floor logic."""
    # Test sync_fulfillment_cost_audit
    audit_payload = {"batch_id": "B-123", "items": [{"id": 1, "cost": 10.5}]}
    audit_res = execute_action("sync_fulfillment_cost_audit", audit_payload, {"access_token": "secret"})
    assert audit_res["status"] == "synced"
    assert audit_res["authenticated"] is True
    assert len(audit_res["audit_id"]) == 16

    # Test update_repricing_floor_limit
    price = 100.0
    repricing_res = execute_action("update_repricing_floor_limit", {"sale_price": price}, {})
    assert repricing_res["status"] == "updated"
    assert repricing_res["new_floor"] == 115.00
    assert "timestamp" in repricing_res

def test_handle_webhook_integration():
    """Test webhook classification for order events."""
    payload = {"order_items": [{"unit_price": 200.0}]}
    result = handle_webhook("orders/paid", payload, {})
    
    assert result["handled"] is True
    assert result["event_type"] == "orders/paid"
    assert result["output"]["status"] == "success"
    assert result["output"]["data"]["net_margin"] > 0

    # Test unhandled event
    unhandled = handle_webhook("UNKNOWN_EVENT", {}, {})
    assert unhandled["handled"] is False

def test_boundary_and_invalid_values():
    """Test resilience against zero, negative, and malformed inputs."""
    # Zero price
    zero_res = execute_action("calculate_net_margin_per_sku", {"sale_price": 0}, {})
    assert zero_res["data"]["net_margin"] == 0.0
    
    # Negative price
    neg_res = execute_action("calculate_net_margin_per_sku", {"sale_price": -50}, {})
    assert neg_res["data"]["net_margin"] == 0.0
    
    # Penalty check: Price < 79.00 and not free shipping
    # 50.00 * 0.11 (Classic) = 5.50
    # 50.00 * 0.06 (Tax) = 3.00
    # Penalty = 5.00
    # Net = 50 - 5.50 - 3.00 - 0 - 5.00 = 36.50
    penalty_res = execute_action("calculate_net_margin_per_sku", {
        "sale_price": 50.0, 
        "fulfillment_fee": 0, 
        "is_free_shipping_enabled": False
    }, {})
    assert penalty_res["data"]["breakdown"]["penalty"] == 5.00
    assert penalty_res["data"]["net_margin"] == 36.50

def test_unsupported_action_raises():
    """Ensure invalid actions raise ValueError."""
    with pytest.raises(ValueError, match="Unsupported action"):
        execute_action("invalid_action", {}, {})