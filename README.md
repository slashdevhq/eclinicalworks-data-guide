<a href="https://slashdev.io/eclinicalworks-data-access"><img src="assets/banner.jpg" alt="Get your data out of eClinicalWorks: scheduled reports, FHIR APIs, HL7 feeds and the full data export. A guide by Slashdev" width="100%"></a>

# How to get your data out of eClinicalWorks

**There are four main ways to get data out of eClinicalWorks (eCW): scheduled eBO reports, FHIR APIs, HL7 interfaces and the full EHI export.** For dashboards, start with scheduled reports. Use FHIR for apps, HL7 for live events, and the EHI export for history or when you change systems.

This guide covers what each route can do, what eClinicalWorks documents in public, and what you still need to ask. It also has a [working example](#try-it-the-example) that joins practice data with ad spend to show what a kept appointment costs and what a new patient is worth.

**Last checked: December 19, 2026.** Slashdev is an independent company. We are not affiliated with, sponsored by or endorsed by eClinicalWorks.

**On this page:** [Pick a route](#pick-a-route) · [eBO reports](#1-ebo-reports) · [FHIR APIs](#2-fhir-apis) · [HL7 interfaces](#3-hl7-interfaces) · [Full export](#4-the-full-ehi-export) · [What to ask](#what-to-ask-eclinicalworks) · [Cost per kept appointment](#what-does-a-kept-appointment-cost) · [Run the example](#try-it-the-example) · [Use your own data](#use-your-own-data) · [Protecting patients](#keep-patient-data-safe) · [Questions](#common-questions)

---

## Pick a route

| You want to | Start with | Why |
|---|---|---|
| Build a dashboard of visits, no-shows or collections | **eBO reports** | They cover appointments and financials, and can be sent on a schedule |
| Link ad spend to patients and revenue | **eBO reports**, plus your ad and form data | You need appointments and payments, not clinical notes |
| Build a patient app | **FHIR APIs** | A standard format, and patients approve the access themselves |
| Let patients book from your website or app | **healow Scheduling API** | It finds open slots and books, changes and cancels visits |
| React when a visit is booked or changed | **HL7 interfaces** | They send a message when something happens |
| Keep a full copy, or move to another EHR | **EHI export** | It covers all the electronic health information stored in the EHR |

**You often need two.** A common setup is one export to load the history, then a scheduled report or feed to keep it current.

---

## The four routes

### 1. eBO reports

**eBO is the eClinicalWorks Business Optimizer, its reporting tool.** For most practices it's the quickest way to a dashboard, because you may not need a developer to get the data out.

- **What it covers:** financial and clinical dashboards, month-end close, denials, days in A/R and appointments.
- **Schedules:** eClinicalWorks says all eBO reports can be scheduled and delivered by email.
- **Custom reports:** eClinicalWorks offers paid consulting and report writing.
- **Accounting:** it can be used with eBO to produce a general ledger extract for outside finance systems.

**Ask first:** which file formats you can export, what your license includes and what a custom report costs. The public page doesn't say.

**Watch out:** a scheduled report can contain patient data. Check where the email goes and who can open it.

Sources: [eBO](https://www.eclinicalworks.com/products-services/ebo/), [financial integrations](https://www.eclinicalworks.com/products-services/interoperability/financial-integrations/)

### 2. FHIR APIs

**FHIR is the standard way for software to read health records.** eClinicalWorks has separate APIs for patient apps, for provider apps, and for bulk access to many patients.

| | What eClinicalWorks documents |
|---|---|
| **Patient app data** | Read-only clinical and demographic data in FHIR R4, such as conditions, medications, labs, encounters and insurance coverage |
| **Version** | US Core 6.1.0 for patient apps, on recent builds of versions 12.0.2 and 12.0.3 |
| **Cost** | Certified FHIR APIs are "at no cost at this time", with at least 30 days' notice before any fee |
| **Turning it on** | The practice enables FHIR through On-Demand Activation inside eClinicalWorks |
| **Speed limit** | 500 calls a minute per practice for the patient-app API |
| **Testing** | A sandbox is available |

**What we didn't find in the patient-app API:** claims, payments or a list of past appointments with their status. That makes it a poor fit for revenue reports.

**Provider and bulk APIs** have their own portal, [fhir.eclinicalworks.com](https://fhir.eclinicalworks.com). It returned an error when we checked, so ask eClinicalWorks for the current list of data it covers.

**The healow Scheduling API is separate.** It searches schedules and books, updates and cancels visits. Developers must sign a pricing agreement with healow before going live, and the limit is 100 calls per 60 seconds. It's built for booking, not for reporting.

Sources: [certified technology page](https://www.eclinicalworks.com/resources/certified-ehr-technology/), [API documentation](https://connect4.healow.com/apps/jsp/dev/r4/apiDocumentation.jsp), [getting started](https://connect4.healow.com/apps/jsp/dev/r4/gettingStarted.jsp)

### 3. HL7 interfaces

**HL7 messages are sent from one system to another when something happens.** They suit live updates, such as keeping a second calendar in sync.

| Message | What it carries |
|---|---|
| **ADT** | Patient demographics, shared with practice management and registration systems. eClinicalWorks can also receive hospital admit, discharge and transfer notices this way |
| **SIU** | Appointments that are booked, changed or cancelled |
| **DFT** | Financial transactions |

eClinicalWorks also documents outbound 837 claim files over SFTP. Two more are inbound, so they won't get data out: 835 payment files from a bank lockbox, and MFN messages that import referring provider lists.

**Ask first:** which messages can be sent *out* of eClinicalWorks for your practice, set-up cost, timeline and testing. We found no public prices. If you track no-shows, ask how they're sent. The public page names the messages for new bookings (S12), changes (S14) and cancellations (S15), and says others are possible.

Sources: [practice management integrations](https://www.eclinicalworks.com/products-services/interoperability/practice-management-integrations/), [financial integrations](https://www.eclinicalworks.com/products-services/interoperability/financial-integrations/)

### 4. The full EHI export

**EHI means electronic health information.** Certified EHRs that store it must be able to export it, for one patient or for the whole practice.

- **One patient:** a user you've authorized can create the export at any time, without help from the vendor. That is a [federal certification requirement](https://www.ecfr.gov/current/title-45/section-170.315).
- **The whole practice:** eClinicalWorks lets you start a *request* for the export. The rule sets no deadline in days, so ask for a date in writing.
- **Format:** the rule says "electronic and in a computable format", with a public link explaining it. eClinicalWorks puts that at [ehi.eclinicalworks.com](https://ehi.eclinicalworks.com), which returned an error when we checked.

**Good for:** loading years of history, keeping your own copy, or changing EHR.

**Not good for:** a daily dashboard. It's a full copy, so expect real work to turn it into reports.

Source: [certified technology page](https://www.eclinicalworks.com/resources/certified-ehr-technology/)

### One more document to read

The [Certified EHR Technology page](https://www.eclinicalworks.com/resources/certified-ehr-technology/) links a document called "ONC Health IT Certification Details and Additional Costs Disclosures". It covers export details and costs, so read it before you ask for a quote. We didn't use it for this guide because it is marked confidential.

### What about direct database access?

We found nothing public from eClinicalWorks about direct SQL access, a read-only copy or a data warehouse feed. That doesn't mean it's impossible. Ask, and mention whether you use the eClinicalWorks cloud or host it yourself.

**Avoid screen scraping.** Tools that log in as a staff member and copy the screen can break with any update, and they blur the record of who looked at what. Use a documented route.

---

## What to ask eClinicalWorks

Copy this into a support case or an email to your account manager:

```text
We want to use our own practice data for reporting. Please tell us in writing:

1. Which eBO license do we have, and which file formats can it export?
2. Can a report be scheduled to a secure folder (SFTP) instead of email?
3. Which of these can we export: appointments with status and booking date,
   charges, payments, adjustments, refunds, referral source?
4. Are the FHIR APIs turned on for us? Which data do the provider and bulk
   APIs cover, and do they include appointments or billing?
5. Which HL7 messages can you send out for us (ADT, SIU, DFT)?
   How are no-shows sent?
6. How do we request the export for our whole practice? What format is it,
   how long does it take, and is billing data included?
7. Is there any read-only database or data warehouse option?
8. What does each option cost, to set up and per month?
```

**Your rights, in short.** Federal [information blocking rules](https://www.ecfr.gov/current/title-45/part-171) limit how EHR vendors can get in the way of access to electronic health information. Vendors can charge some fees. But the [fee exception](https://www.ecfr.gov/current/title-45/section-171.302) doesn't protect a fee for using the certified export to switch EHRs, or a fee to export or convert data that wasn't agreed in writing when you bought the system. If you think a fee breaks the rules, ask a healthcare lawyer.

---

## What does a kept appointment cost?

<img src="assets/ad-to-patient-value.jpg" alt="From ad click to patient value: ad spend by campaign, the lead with its campaign saved, the kept visit matched inside your HIPAA environment, and the money collected over the next 365 days" width="100%">

Google and Meta can tell you what a lead costs. They can't tell you who showed up, who came back or what was paid. That's in your EHR.

<img src="assets/cheapest-lead.jpg" alt="Made-up demo data for five campaigns. Skin Check Promo has the cheapest lead at 17 dollars but the lowest collected value per patient at 232 dollars. Physical Therapy Search has the most expensive lead at 69 dollars and the highest value at 580 dollars" width="100%">

In the demo data, judging by cost per lead alone would put the budget in the wrong place:

| Campaign (made up) | Cost per lead | Cost per kept first visit | Collected per patient, 365 days |
|---|---:|---:|---:|
| Skin Check Promo | **$17.46** | $89.48 | $232.40 |
| New In Town | $28.41 | $68.65 | $297.30 |
| Primary Care Search | $38.92 | **$64.46** | $312.95 |
| Dermatology Search | $61.40 | $103.87 | $364.27 |
| Physical Therapy Search | $69.23 | $115.62 | **$580.09** |

Bold marks the best result in each column. **These numbers are invented to show the method. They aren't benchmarks.**

### How to match a lead to a patient

1. **Save the campaign with every lead.** Store the campaign and click ID when someone fills in a form or calls.
2. **Match on the server, under a BAA.** Compare phone and email with your patient list, after cleaning up the format. Do this inside your HIPAA-covered systems, never in the browser.
3. **Give credit by one clear rule.** In the example, the patient's first lead gets the credit, if it came in before they booked.
4. **Report the match rate.** Some leads will never match, and that makes every campaign look more expensive than it is.

---

## Try it: the example

You need Python 3.10 or newer. There's nothing to install, and nothing leaves your computer.

```bash
git clone https://github.com/slashdevhq/eclinicalworks-data-guide.git
cd eclinicalworks-data-guide
python3 example/run.py
```

It answers six questions, using about 1,500 made-up patients:

| Question | Query |
|---|---|
| What does a kept first appointment cost, per campaign? | [`01_cost_per_kept_appointment.sql`](example/queries/01_cost_per_kept_appointment.sql) |
| How often do patients not show up, by location and provider? | [`02_no_show_rate.sql`](example/queries/02_no_show_rate.sql) |
| What is a new patient worth in the first 365 days? | [`03_patient_value_by_campaign.sql`](example/queries/03_patient_value_by_campaign.sql) |
| How much of what we bill do we collect? | [`04_collections_by_service_line.sql`](example/queries/04_collections_by_service_line.sql) |
| How many leads could we tie to a patient? | [`05_lead_match_rate.sql`](example/queries/05_lead_match_rate.sql) |
| Do patients who wait longer miss more visits? | [`06_booking_lag.sql`](example/queries/06_booking_lag.sql) |

### How we count

Two people can get different answers from the same data. These are the choices we made:

| Number | What we count |
|---|---|
| **Kept first visit** | A new patient's first completed visit, even if they missed or moved an earlier one |
| **Patient value** | Money collected, minus refunds, in the 365 days after that visit. Money paid before the visit, such as a deposit, isn't counted. It's revenue, not profit |
| **Patients still inside their 365 days** | Shown separately and left out of the average. Otherwise recent campaigns look worse than they are |
| **No-show rate** | No-shows divided by completed visits plus no-shows. Cancelled and moved visits are left out |
| **No paid campaign** | Walk-ins, referrals and unpaid sources, plus any lead we couldn't match or that has no campaign ID |

**The mistake that catches most people:** a visit can have several charges, and a charge can have several payments. Join them all at once and the same dollar gets counted more than once. Each query here adds up one table at a time before joining, and the tests check the totals.

---

## Use your own data

1. Export your data and save it as six CSV files, **in a folder outside this one**. Never save them over the demo files in `example/data/`.
2. Rename the columns to match the table below. This is our own simple layout, not an eClinicalWorks format.
3. Run `python3 example/run.py --csv path/to/your/folder`
4. Check the row counts and the data end date it prints against your export.

| File | Columns |
|---|---|
| `patients.csv` | `patient_id`, `first_visit_date`, `location_id`, `birth_year_band` |
| `appointments.csv` | `appointment_id`, `patient_id`, `provider_id`, `location_id`, `service_line`, `booked_on`, `scheduled_for`, `status`, `is_new_patient` |
| `charges.csv` | `charge_id`, `appointment_id`, `patient_id`, `service_date`, `billed_amount`, `allowed_amount` |
| `payments.csv` | `payment_id`, `charge_id`, `paid_on`, `payer_type`, `amount` |
| `leads.csv` | `lead_id`, `created_on`, `source`, `campaign_id`, `patient_id` |
| `ad_spend.csv` | `day`, `source`, `campaign_id`, `campaign_name`, `clicks`, `cost` |

**The loader is strict on purpose,** because a wrong number is worse than an error:

- Dates look like `2025-03-31`, and amounts are plain numbers with no `$` or commas. Ad spend and charges can't be negative, so take out voided charges and their reversals. Refunds go in `payments.csv` as negative amounts.
- Every row needs the same number of values as the header, on one line.
- `status` must be `completed`, `no_show`, `cancelled` or `rescheduled`. Remove visits that haven't happened yet.
- Every ID has to exist in the file it points to. A payment needs its charge, and a charge needs its visit and the same patient as that visit.
- Nothing can be paid, billed or kept after today. The last payment date decides which patients have a full 365 days, so one wrong date would change every value figure.
- `first_visit_date` is the patient's first completed visit, blank if there isn't one. `is_new_patient` is `1` up to and including that visit, then `0`. The two must agree.
- Each `campaign_id` belongs to one `source`, spelled the same in `leads.csv` and `ad_spend.csv`. If two ad platforms use the same ID, add the platform name to each.
- Every `campaign_id` in `leads.csv` needs a row in `ad_spend.csv`, spelled exactly the same. A campaign with no ad spend, such as email, needs a row with `0` cost and clicks. Or leave its ID blank, and it counts as unpaid.
- `ad_spend.csv` has one row per campaign per day. If your export is split by ad group or device, add it up first.

If a lead came from a paid source but has no campaign ID, the program warns you and carries on. Those leads make your campaigns look more expensive than they are.

**Check the sources in table 5.** The program stops on small spelling differences in `source`, such as `Search Ads` for `search_ads`. But if a source is spelled in a way it can't match, such as `google` for `search_ads`, and the lead has no campaign ID, that lead counts as unpaid with no warning.

It stops at the first problem and names the file, and the line if there is one. **It can't spot a wrong number that looks normal,** or rows your export left out.

**Before you trust the result,** compare one month with a report you already rely on, such as visits and collections from eBO. If they don't match, find out why first.

**Use a computer approved for patient data, and keep real exports outside this folder.** Your export is patient data even without names. As a backup, Git ignores any new file here that isn't part of the guide. It can't protect you if you save over a demo file, or force a file in.

---

## Keep patient data safe

- **Sign a BAA first.** Any company that stores or processes this data for you needs a signed Business Associate Agreement. That includes your hosting and any AI tools.
- **Export only what you need.** Cost per kept appointment doesn't need diagnoses, notes or birth dates.
- **Replace names with IDs.** This lowers the risk, but the data still counts as patient data.
- **Don't send patient data to ad platforms.** Do the matching on your side and report totals by campaign.
- **Limit access and log it.** Know who opened what, and when.
- **Watch for small groups.** One patient in one town can be recognizable, even in a total.

---

## Common questions

**Does eClinicalWorks have an API?**
Yes. It has FHIR APIs for patient apps, provider apps and bulk access, plus a separate healow Scheduling API for booking.

**Is the eClinicalWorks API free?**
eClinicalWorks says its certified FHIR APIs are available "at no cost at this time", and promises at least 30 days' notice of fees. The Scheduling API needs a pricing agreement.

**Can I connect eClinicalWorks to Power BI, Tableau or Looker Studio?**
We found no public documentation of a direct connection. The usual approach is to load scheduled reports into a secure database, then connect your dashboard tool to that. Each tool that touches patient data needs a BAA.

**Can I get billing data through the FHIR API?**
Not through the patient-app API, as far as its documentation shows. For billing, look at eBO reports, HL7 DFT messages and 837 claim files.

**How do I get all my data if I leave eClinicalWorks?**
Request the EHI export for your whole practice. Ask for the format, date and any cost in writing, and check that billing, documents and images are included. Do it well before your contract ends.

**How long does the full export take?**
We found no public time frame, and the federal rule doesn't set one in days.

**Does this work with other EHRs?**
The example does. It works with any system that can export appointments, charges and payments. We have [data access guides for other EHRs](https://slashdev.io/ehr-integrations), including athenahealth, ModMed and NextGen.

---

## How we wrote this

- The facts about eClinicalWorks come from its own public pages. We didn't use customer-only manuals or documents marked confidential.
- Where we write "we found nothing public", that's all it means. eClinicalWorks may offer it.
- What you can get depends on your version, license, settings and contract.
- All the patients, campaigns and amounts in the example are made up.
- We tested the six queries against a second, tiny dataset with every answer worked out by hand, then broke the code on purpose to confirm the tests notice. We have not run it on a real eClinicalWorks export.

**Found a mistake?** [Open an issue](CONTRIBUTING.md) with a link to the public page. **This is general information, not legal advice.**

---

## Who makes this

**[Slashdev](https://slashdev.io) is an AI-first software development company.** We build dashboards, integrations and HIPAA-compliant software on top of the EHR a practice already uses. We sign a BAA before any patient data is shared.

| If you need | Start here |
|---|---|
| Help picking a route and building on it | [eClinicalWorks data access](https://slashdev.io/eclinicalworks-data-access) |
| To see which ads bring in patients | [Which marketing brings in patients](https://slashdev.io/healthcare/patient-ltv-attribution-physician-groups) |
| To connect more than one EHR | [EHR integration for physician groups](https://slashdev.io/healthcare/ehr-integration-ecw-athenahealth-nextgen) |

We're building this kind of platform for a medical practice in North Carolina. Read the [Blue Sky MD case study](https://slashdev.io/our-portfolio/blue-sky-md), or **[book a call](https://slashdev.io/book)**.

---

## License

The guide is under [CC BY 4.0](LICENSE): use it anywhere, with credit and a link to Slashdev. The code and demo data in `example/` are under the [MIT License](LICENSE-CODE).

eClinicalWorks, eBO and healow are trademarks of their owners. Slashdev is not affiliated with, sponsored by or endorsed by eClinicalWorks.
