"""Roles, role choices and the permission map (SDS 7.1, REQ-3)."""

# The ten user roles from SRS Table 2.1 / SDS data dictionary.
ROLE_ADMIN = "Administrator"
ROLE_PROCUREMENT = "Procurement Officer"
ROLE_EVALUATOR = "Evaluator"
ROLE_APPROVER = "Approving Authority"
ROLE_FINANCE = "Finance Officer"
ROLE_RECEIVING = "Receiving Officer"
ROLE_LOGISTICS = "Logistics Operator"
ROLE_AUDITOR = "Auditor"
ROLE_SUPPLIER = "Supplier"
ROLE_PANELIST = "Expert Panelist"

ROLE_CHOICES = [
    (ROLE_ADMIN, ROLE_ADMIN),
    (ROLE_PROCUREMENT, ROLE_PROCUREMENT),
    (ROLE_EVALUATOR, ROLE_EVALUATOR),
    (ROLE_APPROVER, ROLE_APPROVER),
    (ROLE_FINANCE, ROLE_FINANCE),
    (ROLE_RECEIVING, ROLE_RECEIVING),
    (ROLE_LOGISTICS, ROLE_LOGISTICS),
    (ROLE_AUDITOR, ROLE_AUDITOR),
    (ROLE_SUPPLIER, ROLE_SUPPLIER),
    (ROLE_PANELIST, ROLE_PANELIST),
]

ALL_ROLES = [r for r, _ in ROLE_CHOICES]

# Named actions used by the decorator and service checks. The map below is the
# single source of truth for "which role may do which action" (REQ-3).
PERMISSIONS = {
    ROLE_ADMIN: {
        "manage_users", "manage_settings", "load_data", "run_evaluation",
        "re_run_review", "view_any",
    },
    ROLE_PROCUREMENT: {
        "create_tender", "publish_tender", "confirm_compliance", "benchmark",
        "rank_bids", "open_negotiation", "finalise_contract", "request_lpo",
        "record_loss", "view_tenders", "view_suppliers",
    },
    ROLE_EVALUATOR: {
        "score_bid", "inspect_goods", "view_assigned_bids",
    },
    ROLE_APPROVER: {
        "decide_award", "view_recommendations",
    },
    ROLE_FINANCE: {
        "capture_invoice", "prepare_voucher", "approve_voucher",
        "view_invoices", "view_match",
    },
    ROLE_RECEIVING: {
        "receive_goods", "view_deliveries",
    },
    ROLE_LOGISTICS: {
        "link_shipment", "run_detector", "decide_recovery", "view_incidents",
    },
    ROLE_AUDITOR: {
        "read_trail", "integrity_check", "export_trail",
    },
    ROLE_SUPPLIER: {
        "submit_bid", "view_own_bids", "view_own_documents",
    },
    ROLE_PANELIST: {
        "panel_rank",
    },
}


def allowed_actions(role):
    return PERMISSIONS.get(role, set())


def can(role, action):
    return action in allowed_actions(role)
