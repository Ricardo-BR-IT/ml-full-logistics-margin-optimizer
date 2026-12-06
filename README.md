# ML-Full-Logistics-Margin-Optimizer (MERCADOLIVRE)

Automates the real-time reconciliation of Mercado Envios Full storage fees and shipping subsidies against net product margins to prevent hidden losses on low-ticket items. It dynamically adjusts price floors based on the exact variable cost of the 'Full' fulfillment fee vs. 'Classic' self-shipping.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/mercadolivre/ml-full-logistics-margin-optimizer
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/mercadolivre/ml-full-logistics-margin-optimizer/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/mercadolivre/ml-full-logistics-margin-optimizer`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/ml-full-logistics-margin-optimizer/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
