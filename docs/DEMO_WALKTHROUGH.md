# Demo Walkthrough: Khagaria District Work Orchestration Platform

Presentation: Tuesday 22 December 2026, 2:40 PM, Google Meet. About 20 minutes in total: 12 to 15 minutes to present, 5 to 8 for questions.

**The story in one line.** One school repair needs three offices. Today each keeps its own record. Our system lodges it once, routes it, flags what is stuck and why, and shows citizens where it stands.

**Roles.** Speaker 1 narrates. Speaker 2 drives the screen and shares it. Swap for the closing if you like. Agree on this before you join.

## Time plan (about 14 minutes)

| Minutes | Part | Who | Screen |
| --- | --- | --- | --- |
| 0:00 to 2:00 | The problem | Speaker 1 | Problem slide, or the app's dashboard |
| 2:00 to 9:30 | Live demo, 8 scenes | Speaker 1 narrates, Speaker 2 drives | App |
| 9:30 to 11:30 | Why it is different, and what we found | Speaker 1 | Comparison slide |
| 11:30 to 13:00 | 60-day plan and what the district gets | Speaker 2 | Plan slide |
| 13:00 to 14:00 | Close and ask | Speaker 1 | Last slide |

## Pre-flight (start 30 minutes before, join the Meet 5 minutes early)

1. Run the reset command (`reset_demo`). Confirm the demo date shows today's date and no override.
2. Start the backend and frontend. Open the app in one browser window with four tabs: Officer, Field, Review, Public. Zoom to 125 percent so it reads over screen share.
3. Do **not** lodge the Beldaur school repair. It happens live in scene 2.
4. Close email, chat, notifications and any tab with personal information.
5. Test the microphone and share a single window, not the whole desktop.
6. Open the backup video in a separate player, ready to share.
7. Keep this file open on a second device, not on the shared screen.

## Scenes

### Scene 1: The district at a glance (30 seconds)
- **Screen:** log in as the **Authority** (the DM). Dashboard.
- **Say:** "This is the DM's view. Works by state, flagged items, and a filter by block and department. Everything starts from one record per work."
- **Show:** the counts and the works table.

### Scene 2: Lodge once (45 seconds)
- **Screen:** Lodge a work. Title "Repair Government Middle School, Beldaur", category school repair, block Beldaur, priority 1, target date about five to six weeks ahead.
- **Say:** "The DM enters the work once. It gets one permanent ID, and from now on every office sees the same record."
- **Show:** the code that appears (KHG-2026-000x).

### Scene 3: The system proposes, the DM decides (90 seconds)
- **Screen:** the proposed plan on the work page.
- **Say:** "The system proposes three tasks from a template. The sanction must finish before the repair starts. The water supply runs in parallel. For each task it suggests an owner and tells us why, in plain words. It never assigns anything on its own."
- **Do:** point at the task graph and the highlighted critical path. Change one suggested owner to show control. Click **Approve plan**.
- **Watch for:** the reasons ("2 open tasks", "3 similar works completed"). There is no hidden score.
- **Say about the amber outline:** "The amber tasks are the critical path, the longest chain of dependent tasks. They decide the finish date. The water supply has slack, meaning it can slip a few days without delaying anything. The target is what the DM asked for, and the projected finish is what this plan delivers. The gap is the buffer."

### Scene 4: The field officer updates, even offline (60 seconds)
- **Screen:** switch to the officer who owns the Administrative Sanction (named on the work page). Open the field view.
- **Say:** "Field staff see only their own tasks, on a phone, in weak signal."
- **Do:** switch on **Work offline**, move the sanction to In progress, then switch offline off and watch the queue sync. If time is short or it misbehaves, skip the offline part and just update the status.

### Scene 5: Time passes (30 seconds)
- **Screen:** switch to the **Coordinator**. Use the demo date control and set the date to three days after the Administrative Sanction deadline shown on the work page.
- **Say:** "To save time in this demo, we move the system date forward. Normally this happens by itself."

### Scene 6: The delay explains itself (90 seconds)
- **Screen:** switch back to the **Authority**, then the Review page.
- **Say:** "The sanction is late. The system tells us why, which office is responsible, and how far it has escalated. This is the list for the review meeting, ranked by how long things have been stuck."
- **Say:** "This delay is on the critical path, so it threatens the finish date for the whole school repair. A delay on the water supply, which has slack, would matter much less. That is why this item ranks first."
- **Do:** record a decision: a new deadline, an approved delay reason ("Extended for revised estimate approval"), and evidence required. If the work returns to Proposed, click **Approve plan** again and say: "Changing the plan means the DM approves again."
- **Say:** "The decision becomes a tracked action with an owner, a date and a proof requirement."

### Scene 7: What citizens see (90 seconds)
- **Screen:** on the work page click **Publish**, then open the Public tab for this work.
- **Say:** "This is the public view. Stage, responsible office, deadline and the approved reason. No internal notes, no workload data, no officer names."
- **Do:** put the officer page and the public page side by side if you can. Submit a short citizen feedback message to show the acknowledgement.

### Scene 8: Everything is on record (30 seconds)
- **Screen:** officer work page, audit trail.
- **Say:** "Every step is logged: who did what, when and why. The log cannot be edited."

## If something breaks

| Problem | What to do |
| --- | --- |
| A click does nothing | Say "let me retry", reload once, and continue |
| A scene fails twice | Skip it with "we tested this earlier", and move on to the next scene |
| The whole app is down | Switch to the backup video, narrate over it, and say so |
| The internet drops | Rejoin. The app runs locally, so the demo itself is unaffected. |

Never apologise at length. A calm recovery looks better than a perfect run.

## Likely questions and short answers

- **How is this different from e-Office?** e-Office moves a file from person to person. We model one work across departments, flag what is stuck and why, and give citizens a view. We would link to e-Office file numbers, not replace it.
- **What does "critical" mean on the graph?** It marks the longest chain of dependent tasks. A delay on it moves the finish date. Other tasks have slack, which is how many days they can slip safely.
- **Is the routing automatic?** It proposes, with reasons. A person approves every assignment.
- **What data do you need from us?** Nothing sensitive to start. Sample data first, then reference linking and file imports.
- **Are officer names public?** Not by default. The portal shows the office. Showing names is the district's decision.
- **Who sees the performance signals?** Only authorities and department heads, as advice. They never go on the public page.
- **Is this real or a mock-up?** It is a working prototype on sample data. Every screen reads and writes through a real backend and database. Login is a prototype switcher that real login would replace.
- **Where would it run?** On district-approved government infrastructure, such as NIC, if the district prefers. We built it to be handed over.
- **Can two people finish this in 60 days?** The prototype already exists. The 60 days go on the real workflows, real data imports, login, hosting and the pilot with two or three departments.

## Be honest about these

- Login is a prototype role switcher.
- Container setup (Docker and PostgreSQL) is written but not yet tested.
- Overdue checks run when someone asks, not on a timer. A real deployment would add a scheduled job.
- The screen for reviewing citizen reports is not built yet. The backend works.
- No map and no Hindi yet. Both are good "next steps".

## Close (one minute)

"In 60 days from your confirmation, you get a pilot on two or three of your real workflows: lodging, routing, flags, the review list and the public page, with documentation and a handover session. We would like to start with the Development Section and one department. Thank you. We would be glad to take questions."
