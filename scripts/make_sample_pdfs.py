"""Generate sample policy PDFs (with deliberate v1/v2 conflicts) into data/policies/."""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).resolve().parent.parent / "data" / "policies"

POLICIES = {
    "HR_Leave-Policy_v1": [
        ("Leave Policy (Version 1, effective January 2024)", [
            ("1. Annual Leave", "Employees are entitled to 18 days of paid annual leave per calendar year. "
             "Leave requests must be submitted at least 7 days in advance through the HR portal."),
            ("2. Sick Leave", "Employees receive 8 days of paid sick leave per year. A medical certificate is "
             "required for sick leave longer than 2 consecutive days."),
        ]),
        ("Leave Policy (Version 1): Carry Forward and Parental Leave", [
            ("3. Carry Forward", "A maximum of 10 unused annual leave days can be carried forward to the next year."),
            ("4. Maternity Leave", "Female employees are entitled to 26 weeks of paid maternity leave."),
        ]),
    ],
    "HR_Leave-Policy_v2": [
        ("Leave Policy (Version 2, effective April 2025)", [
            ("1. Annual Leave", "Employees are entitled to 21 days of paid annual leave per calendar year. "
             "Leave requests must be submitted at least 5 days in advance through the HR portal."),
            ("2. Sick Leave", "Employees receive 10 days of paid sick leave per year. A medical certificate is "
             "required for sick leave longer than 2 consecutive days."),
        ]),
        ("Leave Policy (Version 2): Carry Forward and Parental Leave", [
            ("3. Carry Forward", "A maximum of 12 unused annual leave days can be carried forward to the next year."),
            ("4. Maternity Leave", "Female employees are entitled to 26 weeks of paid maternity leave."),
            ("5. Paternity Leave", "Male employees are entitled to 10 days of paid paternity leave, to be taken "
             "within 3 months of the child's birth."),
        ]),
    ],
    "Finance_Expense-Policy_v1": [
        ("Expense Policy (Version 1)", [
            ("1. Meals on Business Travel", "The meal allowance on business travel is capped at INR 2,000 per day."),
            ("2. Hotel Stay", "Hotel stays are reimbursed up to INR 5,000 per night."),
        ]),
        ("Expense Policy (Version 1): Claims", [
            ("3. Submitting Claims", "Expense claims must be submitted within 30 days of the expense date. "
             "Original receipts are required for every expense above INR 500."),
        ]),
    ],
    "Finance_Expense-Policy_v2": [
        ("Expense Policy (Version 2)", [
            ("1. Meals on Business Travel", "The meal allowance on business travel is capped at INR 3,500 per day."),
            ("2. Hotel Stay", "Hotel stays are reimbursed up to INR 6,500 per night."),
        ]),
        ("Expense Policy (Version 2): Claims", [
            ("3. Submitting Claims", "Expense claims must be submitted within 45 days of the expense date. "
             "Original receipts are required for every expense above INR 500."),
        ]),
    ],
    "HR_WFH-Policy_v1": [
        ("Work From Home Policy", [
            ("1. Eligibility", "Employees may work from home up to 2 days per week with prior approval from their manager."),
            ("2. Core Hours", "Employees working from home must be available online during core hours, 11 AM to 4 PM."),
            ("3. Internet Reimbursement", "Employees receive an internet reimbursement of INR 1,000 per month."),
        ]),
    ],
    "IT_Security-SOP_v1": [
        ("IT Security Standard Operating Procedure", [
            ("1. Passwords", "Passwords must be at least 12 characters long and must be changed every 90 days."),
            ("2. Multi-Factor Authentication", "Multi-factor authentication (MFA) is mandatory for email, VPN and all "
             "company applications."),
        ]),
        ("IT Security SOP: Devices and Incidents", [
            ("3. Devices", "USB storage drives are not allowed on company laptops. Laptops must lock automatically "
             "after 5 minutes of inactivity."),
            ("4. Incident Reporting", "Security incidents such as phishing emails or lost laptops must be reported to "
             "security@company.com within 1 hour."),
        ]),
    ],
}


def build(name: str, pages: list) -> None:
    styles = getSampleStyleSheet()
    story = []
    for i, (title, sections) in enumerate(pages):
        if i:
            story.append(PageBreak())
        story.append(Paragraph(title, styles["Title"]))
        for heading, body in sections:
            story += [Paragraph(heading, styles["Heading2"]), Paragraph(body, styles["BodyText"]), Spacer(1, 8)]
    SimpleDocTemplate(str(OUT / f"{name}.pdf"), pagesize=A4).build(story)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, pages in POLICIES.items():
        build(name, pages)
    print(f"Created {len(POLICIES)} PDFs in {OUT}")
