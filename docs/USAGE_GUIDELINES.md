# BestNotes MCP Server: Usage Guidelines

---

## How to Access It

1. Open your browser and go to **claude.ai**
2. Log in to your organization's Claude account
3. Start a new conversation

That is it. The BestNotes connection has been set up at the organization level, so it is already available in your account. You do not need to install anything or configure anything.

---

## Confirming It Is Working

Before you start, it is a good idea to confirm the BestNotes tools are loaded. In any Claude conversation, type:

> List the BestNotes MCP tools available

Claude should respond with a list of 19 tools. If it does, you are good to go. If it says it does not have access to any BestNotes tools, see the troubleshooting section at the bottom of this document.

Below is an example of what the response should look like:

![Tools list in Claude](/Users/dev/Documents/BestNotes-MCP/docs/Tools.png)

---

## What You Can Ask Claude to Do

Below are the most common things you will use this for, written as natural examples. You do not need to use exact phrasing. Claude understands context. These are just to give you an idea of how to talk to it.

---

### Looking Up a Patient

**Find a patient by name:**

> Search for patient Jane Smith.

> Look up Ronald Addison in BestNotes.

Claude will find the patient and show you their basic information including their CID (contact ID number). The CID is how BestNotes identifies each patient and Claude will use it automatically in follow-up questions.

**What if there are two patients with the same name?**

Claude will show you both and ask you which one you mean. You can clarify by date of birth, program, or any other detail you know.

---

### Getting a Full Patient Profile

> Pull up patient Brionne Johnson.

> Show me everything we have on Joseph Ashe.

> Give me a full summary of patient 571.

This is the most powerful command. Claude will pull demographics, active diagnoses, current medications, allergies, vitals, account balance, problem list, insurance payers, recent activity log (last 90 days), and upcoming appointments, all in one response.

---

### Clinical Information

**Diagnoses, medications, and allergies:**

> What are the current diagnoses for Ronald Addison?

> Show me the medications and allergies for patient 335.

> Does Brionne Johnson have any documented allergies?

**Problem list (goals, objectives, interventions):**

> Show me the clinical problem list for Joseph Ashe.

> What are the goals and objectives for patient 571?

**Treatment plans (Master Treatment Plan, Intake Assessment, etc.):**

> Show me the Master Treatment Plan for Ronald Addison.

> Pull up the intake assessment for Brionne Johnson.

> What does the Comprehensive Diagnostic Assessment say for patient 129?

**Vitals:**

> What were the last recorded vitals for patient 571?

---

### Notes and Activity Log

**Recent notes:**

> Show me the last 10 notes for Brionne Johnson.

> What was documented for patient 335 in April?

> Show me all progress notes for Joseph Ashe since March 1st.

**Specific note types:**

> Show me the group therapy notes for patient 571 this month.

> Pull up the template notes for Ronald Addison from February.

**Creating a note:**

> Create a progress note for patient 571, authored by Daniel Sachariah. The note should say: "Client attended individual session. Discussed coping strategies and discharge planning. No acute safety concerns."

Claude will look up Daniel's staff ID automatically and create the note in BestNotes. It will give you back the note ID when done.

---

### Appointments

> What appointments does Brionne Johnson have coming up?

> Show me today's appointments.

> Did Ronald Addison have any no-shows in the last 30 days?

---

### Financial and Billing

> What is the current account balance for patient 335?

> Show me the insurance payers on file for Brionne Johnson.

> Pull up the billing history for patient 571.

---

### Registering a New Patient or Contact

> Register a new client named Sarah Thompson, date of birth March 15, 1990, female.

> Add a new contact (regular type) named Michael Thompson, he's a family member.

Claude will create the record in BestNotes and give you the new CID.

**Linking a family member or related contact to a patient:**

> Link Michael Thompson (CID 630) to patient Sarah Thompson (CID 628) as her brother.

---

### Forms and Custom Data Fields

> Show me the Demographics form data for patient 615.

> What is in the Portal Custom form for Brionne Johnson?

> Update the Highest Education Level field for patient 615 to "Bachelor's Degree."

---

### Staff and Definitions

> List all active staff members.

> What note types are available in BestNotes?

> What relationship codes are available?

---

## Tips for Getting the Best Results

**You can use names or CIDs interchangeably.** If you know the CID, use it. It is faster. If you only have a name, Claude will look it up first.

> Show me the treatment plan for CID 571.

is the same as

> Show me the treatment plan for Brionne Johnson.

**Be specific about time ranges when asking for notes.** BestNotes has a lot of activity log entries. Giving Claude a date range helps narrow it down.

> Show me notes for patient 335 between March 1st and April 30th.

**You can ask follow-up questions in the same conversation.** Claude remembers what you were talking about, so you do not need to repeat yourself.

> Pull up Brionne Johnson.
>
> *(Claude shows the summary)*
>
> Now show me her treatment plan.
>
> *(Claude already knows who you mean, no need to repeat the name)*

**Ask Claude to summarize or compare.** Claude is not just pulling raw data. It can interpret and summarize it for you.

> Summarize the key clinical concerns for patient 571 based on her diagnoses and problem list.

> Compare the diagnoses for patients 335 and 129 side by side.

**For creating notes, always tell Claude who the author is.** Notes in BestNotes require a valid staff member as the author. Just say the person's name and Claude will look up their ID.

---

## If Something Does Not Look Right

If Claude returns empty data or something looks off, please check the information directly in BestNotes first. In some cases, data exists in the system but is not returned by the API in the way the tool expects. This has happened before and we fix it quickly when reported.

If you confirm the data is in BestNotes but Claude is still not showing it, please report it with:

- The patient name or CID
- What you asked Claude
- What you expected to see
- What Claude actually returned

---

## Troubleshooting

**Claude says it does not have BestNotes tools:**

1. Go to your Claude account settings (top right corner of claude.ai).
2. Look for a section called Integrations or Connectors.
3. Check if the BestNotes MCP connector is listed and shows as connected. It should appear there by name.
4. If it shows as disconnected, click reconnect. Claude will ask you to authorize the connection. Follow the prompts.
5. If the connector is missing entirely, contact your administrator to re-add it.

Below is an example of what the Connectors settings page looks like and where the BestNotes MCP connector should appear:

![Connectors settings page](/Users/dev/Documents/BestNotes-MCP/docs/Connectors.png)

