def build_user_metadata(
    first_name,
    last_name,
    phone,
    user_type,
    activity_type=None,
    legal_form=None,
    wants_accountant_support="no",
    accountant_id=None,
):
    return {
        "first_name": first_name,
        "last_name": last_name,
        "phone": phone,
        "user_type": user_type,
        "activity_type": activity_type,
        "legal_form": legal_form,
        "wants_accountant_support": wants_accountant_support,
        "accountant_id": accountant_id,
    }
