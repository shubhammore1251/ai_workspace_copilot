from fastapi import HTTPException


def normalize_gmail_send_arguments(arguments: dict) -> dict:
    """Match the Composio Gmail send schema: recipient_email is scalar; cc/bcc are lists."""
    args = dict(arguments or {})
    recipients = args.get("recipient_email", args.get("to"))
    recipients = recipients if isinstance(recipients, list) else [recipients]
    recipients = [
        item.strip() for item in recipients
        if isinstance(item, str) and item.strip()
    ]
    if not recipients or any("@" not in item for item in recipients):
        raise HTTPException(status_code=422, detail="Enter a valid recipient email address.")
    args["recipient_email"] = ", ".join(recipients)
    args.pop("to", None)

    for optional_recipient in ("cc", "bcc"):
        values = args.get(optional_recipient)
        if values is None or values == "":
            args.pop(optional_recipient, None)
            continue
        if isinstance(values, str):
            values = values.replace(";", ",").split(",")
        if not isinstance(values, list):
            raise HTTPException(
                status_code=422,
                detail=f"{optional_recipient.upper()} must be a list of email addresses.",
            )
        normalized_values = [
            item.strip() for item in values
            if isinstance(item, str) and item.strip()
        ]
        if any("@" not in item for item in normalized_values):
            raise HTTPException(
                status_code=422,
                detail=f"Enter valid {optional_recipient.upper()} email addresses.",
            )
        if normalized_values:
            args[optional_recipient] = normalized_values
        else:
            args.pop(optional_recipient, None)
    return args

