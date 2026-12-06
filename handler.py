import json
import hmac
import hashlib
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from datetime import datetime, timezone
from typing import Any, Dict

def _to_dec(val: Any) -> Decimal:
    """Safely converts input to Decimal with 2-decimal precision."""
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0.00")

class MarginOptimizer:
    """Core domain logic for Mercado Livre logistics and profitability."""
    
    TAX_RATES = {"simples_nacional": Decimal("0.06"), "lucro_presumido": Decimal("0.16")}
    PREMIUM_FEE = Decimal("0.19")
    CLASSIC_FEE = Decimal("0.11")
    FIXED_COST_THRESHOLD = Decimal("79.00")
    FIXED_COST_PENALTY = Decimal("5.00")

    def compute_margin(self, data: Dict) -> Dict:
        price = _to_dec(data.get("sale_price", 0))
        fulfillment = _to_dec(data.get("fulfillment_fee", 0))
        tax_regime = data.get("tax_regime", "simples_nacional")
        is_free = bool(data.get("is_free_shipping_enabled", False))
        
        if price <= 0:
            return {"net_margin": 0.0, "margin_pct": 0.0, "breakdown": {"fee": 0.0, "tax": 0.0, "fulfillment": 0.0, "penalty": 0.0}}

        fee_rate = self.PREMIUM_FEE if is_free else self.CLASSIC_FEE
        marketplace_fee = (price * fee_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        tax_amount = (price * self.TAX_RATES.get(tax_regime, Decimal("0.06"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        
        # Penalty applies only if price is below threshold AND it's not a free shipping item (which already carries higher fees)
        penalty = self.FIXED_COST_PENALTY if (price < self.FIXED_COST_THRESHOLD and not is_free) else Decimal("0.00")
        
        net_margin = price - marketplace_fee - tax_amount - fulfillment - penalty
        
        return {
            "net_margin": float(net_margin),
            "margin_pct": float((net_margin / price * 100).quantize(Decimal("0.01"))),
            "breakdown": {
                "fee": float(marketplace_fee),
                "tax": float(tax_amount),
                "fulfillment": float(fulfillment),
                "penalty": float(penalty)
            }
        }

def execute_action(action: str, payload: Dict, tenant_ctx: Dict) -> Dict:
    """Executes domain actions for the logistics optimizer."""
    optimizer = MarginOptimizer()
    
    if action == "calculate_net_margin_per_sku":
        return {"status": "success", "data": optimizer.compute_margin(payload)}
    
    elif action == "sync_fulfillment_cost_audit":
        audit_id = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
        return {"status": "synced", "audit_id": audit_id, "authenticated": bool(tenant_ctx.get("access_token"))}
    
    elif action == "update_repricing_floor_limit":
        price = _to_dec(payload.get("sale_price", 0))
        floor = (price * Decimal("1.15")).quantize(Decimal("0.01"))
        return {"status": "updated", "new_floor": float(floor), "timestamp": datetime.now(timezone.utc).isoformat()}
    
    raise ValueError(f"Unsupported action: {action}")

def handle_webhook(event_type: str, payload: Dict, tenant_ctx: Dict) -> Dict:
    """Classifies and processes Mercado Livre webhooks."""
    handled = False
    result = {}
    
    if event_type in ["orders/paid", "order.created"]:
        # Extract price from nested order structure
        total = payload.get("total_amount") or payload.get("order_items", [{}])[0].get("unit_price", 0)
        result = execute_action("calculate_net_margin_per_sku", {"sale_price": total}, tenant_ctx)
        handled = True
    elif event_type == "PAYMENT_OVERDUE":
        handled = True
        result = {"action": "notify_finance", "severity": "high"}
        
    return {
        "handled": handled,
        "event_type": event_type,
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "output": result
    }

def verify_signature(secret: str, message: str, signature: str) -> bool:
    """Verifies HMAC-SHA256 signature for incoming webhooks."""
    computed = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, signature)