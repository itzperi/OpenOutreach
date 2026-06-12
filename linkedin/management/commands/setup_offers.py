import re
import os
import sys
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.db import transaction
from linkedin.models import Campaign, LinkedInProfile, SiteConfig, SearchKeyword

KEYWORDS_MAP = {
    1: ["dental clinic", "physiotherapy clinic", "chiropractor", "dental practice owner", "clinic manager"],
    2: ["business owner", "startup founder", "agency director", "consultancy partner"],
    3: ["ecommerce founder", "D2C brand founder", "shopify merchant", "retail director"],
    4: ["managing director chit fund", "NBFC founder", "cooperative society president"],
    5: ["B2B founder", "SaaS founder", "agency partner", "logistics director"],
    6: ["managing partner law firm", "personal injury lawyer", "immigration attorney", "law firm owner"],
    7: ["independent financial advisor", "mortgage broker director", "financial advisor partner"],
    8: ["roofing contractor", "solar installer director", "HVAC service owner", "plumbing contractor"],
    9: ["veterinary clinic owner", "veterinary practice manager", "vet clinic director"],
    10: ["managing director recruitment agency", "recruitment firm owner", "staffing agency partner"],
    11: ["freight broker owner", "logistics director", "freight forwarder manager"],
    12: ["branch manager letting agent", "estate agency director", "property management director"],
    13: ["registered manager domiciliary care", "home care agency director", "care provider manager"],
    14: ["funeral director", "funeral home owner", "crematorium director"],
    15: ["chiropractic clinic owner", "medical spa director", "optometry clinic owner"],
    16: ["solar energy director", "roofing business owner", "lead generation director"],
    17: ["operations director NBFC", "cooperative society managing director", "care home operations manager"],
    18: ["B2B sales director", "SaaS VP sales", "marketing agency founder"],
    19: ["local business owner", "small business marketing director", "contractor owner"],
    20: ["software founder", "vertical SaaS director", "AI entrepreneur"],
}

class Command(BaseCommand):
    help = "Parse offers document and setup LinkedIn profile + 20 campaigns"

    def add_arguments(self, parser):
        parser.add_argument("--password", default="", help="LinkedIn account password")
        parser.add_argument("--email", default="itzmeperi@gmail.com", help="LinkedIn login email")
        parser.add_argument("--booking-link", default="https://calendly.com/periyanan-p", help="Default booking link for campaigns")
        parser.add_argument("--llm-key", default="", help="Google Gemini/OpenAI API Key")
        parser.add_argument("--dry-run", action="store_true", help="Parse and print without saving to DB")

    def handle(self, *args, **options):
        offers_file = os.path.join("scratch", "offers_document.txt")
        if not os.path.exists(offers_file):
            self.stderr.write(f"Error: {offers_file} does not exist. Please run docx extraction first.")
            sys.exit(1)

        self.stdout.write("Parsing offers document...")
        with open(offers_file, "r", encoding="utf-8") as f:
            content = f.read()

        # Regex to match: OFFER <number> | or — <name>
        pattern = re.compile(r'^\s*OFFER\s+(\d+)\s*(?:\||—)\s*(.*)$', re.MULTILINE)
        matches = list(pattern.finditer(content))

        offers = []
        for i, match in enumerate(matches):
            num = int(match.group(1))
            name = match.group(2).strip()
            start_idx = match.end()
            end_idx = matches[i+1].start() if i + 1 < len(matches) else len(content)
            body = content[start_idx:end_idx].strip()

            lines = [line.strip() for line in body.splitlines() if line.strip()]
            desc_lines = []
            for line in lines:
                if any(marker in line for marker in ["⚠ THE PROBLEM", "💸 WHAT THIS", "⚙ WHAT YOU", "📬 HOW TO", "✅ HOW TO", "🎯 CLOSING", "📌 PROOF", "🔄 Retainer"]):
                    break
                desc_lines.append(line)

            target_audience = " ".join(desc_lines) if desc_lines else "Target audience for " + name
            objective = (
                f"Connect with leads in the target audience ({target_audience}).\n"
                f"Goal: Engage them in conversation to understand their pain points using the Mom Test methodology.\n"
                f"Transition to pitching only when a fit is established, and direct them to book a 15-minute demo/consultation."
            )

            offers.append({
                "num": num,
                "name": name,
                "body": body,
                "objective": objective
            })

        self.stdout.write(f"Parsed {len(offers)} offers successfully.")

        if options["dry_run"]:
            self.stdout.write("Dry run requested. Printing parsed offers:")
            for off in offers:
                self.stdout.write(f"Offer {off['num']}: {off['name']}")
                self.stdout.write(f"  Objective: {off['objective'][:120]}...")
                self.stdout.write(f"  Body length: {len(off['body'])} chars")
            return

        # Start database operations
        with transaction.atomic():
            # 1. User & LinkedInProfile setup
            email = options["email"]
            password = options["password"] or "CHANGE_ME_IN_DJANGO_ADMIN"
            username_handle = email.split("@")[0].lower().replace(".", "_").replace("+", "_")

            user, created_user = User.objects.get_or_create(
                username=username_handle,
                defaults={"is_staff": True, "is_active": True, "email": email}
            )
            if created_user:
                user.set_unusable_password()
                user.save()
                self.stdout.write(f"Created Django User: {username_handle}")
            else:
                self.stdout.write(f"Found existing Django User: {username_handle}")

            profile, created_profile = LinkedInProfile.objects.get_or_create(
                user=user,
                defaults={
                    "linkedin_username": email,
                    "linkedin_password": password,
                    "active": True,
                    "legal_accepted": True,
                }
            )
            if created_profile:
                self.stdout.write("Created LinkedInProfile linked to user.")
            else:
                profile.linkedin_username = email
                if options["password"]:
                    profile.linkedin_password = password
                profile.active = True
                profile.legal_accepted = True
                profile.save()
                self.stdout.write("Updated existing LinkedInProfile.")

            # 2. SiteConfig (LLM configuration) setup
            llm_key = options["llm_key"] or os.environ.get("GOOGLE_API_KEY", "")
            if llm_key:
                cfg = SiteConfig.load()
                cfg.llm_provider = SiteConfig.LLMProvider.GOOGLE
                cfg.llm_api_key = llm_key
                cfg.ai_model = "gemini-2.5-flash"
                cfg.save()
                self.stdout.write("Configured SiteConfig to use Google Gemini API.")
            else:
                self.stdout.write("Warning: No LLM key supplied and GOOGLE_API_KEY env var is missing.")

            # 3. Campaign & SearchKeywords creation
            for off in offers:
                # Use standard name format for Campaign (unique name)
                camp_name = f"Offer {off['num']}: {off['name']}"
                campaign, created_camp = Campaign.objects.get_or_create(
                    name=camp_name,
                    defaults={
                        "product_docs": off["body"],
                        "campaign_objective": off["objective"],
                        "booking_link": options["booking_link"],
                    }
                )

                if created_camp:
                    self.stdout.write(f"Created Campaign: {camp_name}")
                else:
                    campaign.product_docs = off["body"]
                    campaign.campaign_objective = off["objective"]
                    if options["booking_link"]:
                        campaign.booking_link = options["booking_link"]
                    campaign.save()
                    self.stdout.write(f"Updated Campaign: {camp_name}")

                # Associate campaign with the user
                campaign.users.add(user)

                # Seed keywords for this campaign
                keywords = KEYWORDS_MAP.get(off["num"], [])
                for kw in keywords:
                    SearchKeyword.objects.get_or_create(
                        campaign=campaign,
                        keyword=kw
                    )
                if keywords:
                    self.stdout.write(f"  Seeded {len(keywords)} search keywords.")

        self.stdout.write(self.style.SUCCESS("All offers and configurations populated successfully!"))
