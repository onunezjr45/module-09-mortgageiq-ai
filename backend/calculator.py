"""Educational fixed-rate amortization, excluding taxes and other costs."""
from schemas import PaymentRequest

def payment(request: PaymentRequest):
    """Calculate level monthly principal and interest, including zero-rate case."""
    n = request.years * 12
    rate = request.annual_rate_percent / 1200
    monthly = request.principal / n if rate == 0 else request.principal * rate / (1 - (1 + rate) ** -n)
    return {"monthly_principal_interest": round(monthly, 2),
            "total_interest": round(monthly * n - request.principal, 2),
            "note": "Illustrative math only; excludes taxes, insurance, fees and other costs. Not a loan quote or recommendation."}
