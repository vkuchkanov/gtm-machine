"""Campaign copy — G4-H1, displacement angle.

Thesis under test: commercial owners at UK/IE independent hotels that already run
a chatbot will book a call when shown the specific points where their booking
flow loses guests. Copy must therefore lead with an OBSERVATION, not a product.

{{property_observation}} is populated at send time by the S3 site scan
(e.g. "your chat widget hands off to a contact form after 9pm").
An email that ships with this field unfilled must not send.
"""

CAMPAIGN = {
    "campaign_id": "G4-H1-C1",
    "hypothesis_id": "G4-H1",
    "sender": {"sender_name": "YOUR NAME", "sender_title": "YOUR COMPANY",
               "booking_link": "https://calendly.com/YOUR-HANDLE/15min"},
    # Apollo appends its own signature (Regards / CEO / LinkedIn / mailto / image).
    # DECISION 2026-07-27: disable it in Apollo so the body sign-off stands alone
    # and the link budget stays at 1. This is a UI-only setting — no API exists.
    "requires_platform_signature_disabled": True,
    "emails": [
        {
            "variant": "A — observation-led",
            "day": 0,
            "subject": "{{company}} — three booking drop-offs",
            "body": """Hi {{first_name}},

I went through {{company}}'s booking flow last week — {{property_observation}}.

In most setups like that, chat answers questions but doesn't step in when a guest hesitates mid-booking, which is where the reservation goes to an OTA. Uncertainty, not price, is usually why people leave a direct site.

Worth 15 minutes? {{booking_link}}

{{sender_name}}
{{sender_title}}

If this isn't relevant, tell me and I won't contact you again.""",
        },
        {
            "variant": "B — number-led",
            "day": 0,
            "subject": "{{company}}: OTA mix vs direct",
            "body": """Hi {{first_name}},

At a hundred rooms, shifting ten points of OTA share to direct is worth roughly £80k a year in commission you keep rather than pay.

Most properties lose those bookings on their own website, not on price — a guest hesitates, doesn't get an answer, and finishes on Booking.com.

I mapped where that happens on {{company}}'s flow. Worth 15 minutes to talk it through?

{{sender_name}}
{{sender_title}}

If this isn't useful, say so and I won't contact you again.""",
        },
        {
            "variant": "C — question-led",
            "day": 0,
            "subject": "{{company}}'s 9pm bookings",
            "body": """Hi {{first_name}},

When a guest on {{company}}'s site has a question at 9pm and doesn't get an answer, where does that booking end up?

I've been looking at how independent hotels lose direct bookings at exactly that moment. {{property_observation}}

Happy to share what I found — 15 minutes?

{{sender_name}}
{{sender_title}}

Not for you? I won't email again.""",
        },
        {
            "variant": "Follow-up (day +3, same thread)",
            "day": 3,
            "is_followup": True,
            "subject": "re: {{company}} — three booking drop-offs",
            "body": """Hi {{first_name}},

Quick follow-up. The specific thing I noticed on {{company}}'s booking page was {{property_observation}} — small, but it's the point where guests tend to bail to an OTA.

Still happy to walk through it in 15 minutes if useful.

{{sender_name}}""",
        },
    ],
}
