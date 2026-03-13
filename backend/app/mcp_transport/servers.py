from __future__ import annotations

"""FastMCP servers for FinCore mock banking APIs.

These servers wrap the existing in-process tool functions under
`app.mcp_servers.*.server` and expose them via the MCP protocol.

Design goals:
- Typed inputs/outputs using Pydantic models.
- No duplication of business logic: call existing functions.
- Can be mounted into FastAPI (HTTP/SSE) for a zero-extra-process demo.
"""

from typing import Any, Dict, Optional

from fastmcp import FastMCP
from pydantic import BaseModel, Field

from app.mcp_servers.compliance import server as compliance
from app.mcp_servers.core_banking import server as core_banking
from app.mcp_servers.credit import server as credit
from app.mcp_servers.fraud import server as fraud


# -----------------
# Core banking MCP
# -----------------


class GetAccountSummaryIn(BaseModel):
    customer_id: str = Field(..., description="Customer id")


class GetAccountSummaryOut(BaseModel):
    customer_id: str
    accounts: list[dict[str, Any]]
    total_balance: float


class GetTransactionsIn(BaseModel):
    account_id: str
    limit: int = Field(20, ge=1, le=200)


class GetTransactionsOut(BaseModel):
    account_id: str
    transactions: list[dict[str, Any]]


class GetAccountStatusIn(BaseModel):
    account_id: str


class GetAccountStatusOut(BaseModel):
    account_id: str
    status: str
    type: str
    balance: float


core_banking_mcp = FastMCP("core_banking_mcp")


@core_banking_mcp.tool(name="get_account_summary", description="Account balance and accounts for a customer")
def mcp_get_account_summary(inp: GetAccountSummaryIn) -> GetAccountSummaryOut:
    return GetAccountSummaryOut(**core_banking.get_account_summary(inp.customer_id))


@core_banking_mcp.tool(name="get_transactions", description="Recent transactions for an account")
def mcp_get_transactions(inp: GetTransactionsIn) -> GetTransactionsOut:
    return GetTransactionsOut(**core_banking.get_transactions(inp.account_id, limit=inp.limit))


@core_banking_mcp.tool(name="get_account_status", description="Status and balance for a single account")
def mcp_get_account_status(inp: GetAccountStatusIn) -> GetAccountStatusOut:
    return GetAccountStatusOut(**core_banking.get_account_status(inp.account_id))


# ---------
# Credit MCP
# ---------


class GetCreditScoreIn(BaseModel):
    customer_id: str


class GetCreditScoreOut(BaseModel):
    customer_id: str
    credit_score: int


class GetActiveLoansIn(BaseModel):
    customer_id: str


class GetActiveLoansOut(BaseModel):
    customer_id: str
    loans: list[dict[str, Any]]


class CheckLoanEligibilityIn(BaseModel):
    customer_id: str
    amount: float = Field(..., gt=0)
    loan_type: str


class CheckLoanEligibilityOut(BaseModel):
    customer_id: str
    loan_type: str
    requested_amount: float
    credit_score: int
    active_principal: float
    approved: bool
    reason: str


credit_mcp = FastMCP("credit_mcp")


@credit_mcp.tool(name="get_credit_score", description="Fetch a customer's credit score (mock)")
def mcp_get_credit_score(inp: GetCreditScoreIn) -> GetCreditScoreOut:
    return GetCreditScoreOut(**credit.get_credit_score(inp.customer_id))


@credit_mcp.tool(name="get_active_loans", description="Fetch a customer's active loans (mock)")
def mcp_get_active_loans(inp: GetActiveLoansIn) -> GetActiveLoansOut:
    return GetActiveLoansOut(**credit.get_active_loans(inp.customer_id))


@credit_mcp.tool(name="check_loan_eligibility", description="Check eligibility for a loan request (mock)")
def mcp_check_loan_eligibility(inp: CheckLoanEligibilityIn) -> CheckLoanEligibilityOut:
    return CheckLoanEligibilityOut(**credit.check_loan_eligibility(inp.customer_id, amount=inp.amount, loan_type=inp.loan_type))


# ---------
# Fraud MCP
# ---------


class ScoreTransactionRiskIn(BaseModel):
    transaction_id: str


class ScoreTransactionRiskOut(BaseModel):
    transaction_id: str
    risk_score: float
    reasons: list[str]


class CheckPayeeReputationIn(BaseModel):
    payee_id: str


class CheckPayeeReputationOut(BaseModel):
    payee_id: str
    reputation: str


class GetFraudAlertsIn(BaseModel):
    customer_id: str


class GetFraudAlertsOut(BaseModel):
    customer_id: str
    alerts: list[dict[str, Any]]


fraud_mcp = FastMCP("fraud_mcp")


@fraud_mcp.tool(name="score_transaction_risk", description="Risk score for a transaction (0-1)")
def mcp_score_transaction_risk(inp: ScoreTransactionRiskIn) -> ScoreTransactionRiskOut:
    return ScoreTransactionRiskOut(**fraud.score_transaction_risk(inp.transaction_id))


@fraud_mcp.tool(name="check_payee_reputation", description="Lookup payee reputation")
def mcp_check_payee_reputation(inp: CheckPayeeReputationIn) -> CheckPayeeReputationOut:
    return CheckPayeeReputationOut(**fraud.check_payee_reputation(inp.payee_id))


@fraud_mcp.tool(name="get_fraud_alerts", description="High risk fraud alerts for a customer")
def mcp_get_fraud_alerts(inp: GetFraudAlertsIn) -> GetFraudAlertsOut:
    return GetFraudAlertsOut(**fraud.get_fraud_alerts(inp.customer_id))


# --------------
# Compliance MCP
# --------------


class GetRbiRulesIn(BaseModel):
    category: Optional[str] = None
    product_id: Optional[str] = None


class GetRbiRulesOut(BaseModel):
    category: Optional[str]
    product_id: Optional[str]
    rules: list[dict[str, Any]]


class GetKycStatusIn(BaseModel):
    customer_id: str


class GetKycStatusOut(BaseModel):
    customer_id: str
    kyc_status: str


class CheckProductRestrictionsIn(BaseModel):
    customer_id: str
    product_id: str


class CheckProductRestrictionsOut(BaseModel):
    customer_id: str
    product_id: str
    allowed: bool
    reason: str


compliance_mcp = FastMCP("compliance_mcp")


@compliance_mcp.tool(name="get_rbi_rules", description="Lookup relevant RBI/DPDP rules (mock)")
def mcp_get_rbi_rules(inp: GetRbiRulesIn) -> GetRbiRulesOut:
    return GetRbiRulesOut(**compliance.get_rbi_rules(category=inp.category, product_id=inp.product_id))


@compliance_mcp.tool(name="get_kyc_status", description="Get KYC status for a customer")
def mcp_get_kyc_status(inp: GetKycStatusIn) -> GetKycStatusOut:
    return GetKycStatusOut(**compliance.get_kyc_status(inp.customer_id))


@compliance_mcp.tool(name="check_product_restrictions", description="Check if a product is allowed for a customer")
def mcp_check_product_restrictions(inp: CheckProductRestrictionsIn) -> CheckProductRestrictionsOut:
    return CheckProductRestrictionsOut(**compliance.check_product_restrictions(inp.customer_id, inp.product_id))


# ---------------
# FastAPI mounting
# ---------------


def mount_all(app: Any, prefix: str = "/mcp") -> None:
    """Mount all MCP servers onto a FastAPI app.

    FastMCP can expose an ASGI app; we mount each server at a stable path.
    """

    # FastMCP 2.2.x exposes an ASGI app via `sse_app()`.
    app.mount(f"{prefix}/core_banking", core_banking_mcp.sse_app())
    app.mount(f"{prefix}/credit", credit_mcp.sse_app())
    app.mount(f"{prefix}/fraud", fraud_mcp.sse_app())
    app.mount(f"{prefix}/compliance", compliance_mcp.sse_app())
