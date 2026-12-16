# Invitations and linking users

Use **Admin → Access → User linking checklist** for a live review of each
account's visible activity and missing assignments.

1. Create the organisation and teams under **Users & Teams**.
2. Connect the organisation's GitHub, Jira and secondary Calendar sources.
   A connection belongs to one organisation. Keep source credentials separate
   from member sign-in accounts.
   If organisations share a provider site, create a separate connection in each
   organisation and assign only the required resources to its teams.
3. Invite each person's Google email to the correct team. Choose Manager for
   team-wide activity or Member for personal activity. The invite form registers
   access in DataHub. It does not send invitations to upstream providers.
4. Sync the sources, then assign the intended repositories, Jira projects and
   calendars to that team under **Access**.
5. Map each member's identities using observed activity. GitHub uses the login,
   Jira uses the account ID, and Calendar uses the event email. Confirm ownership
   before saving. Each provider connection needs its own identity mapping.
6. Give the person the relevant upstream project/repository access separately.
   Assign Jira issues to the person. Invite them to Calendar events when using
   personal views. Joining a board or sharing a calendar does not make them the
   assignee or attendee of all records.
7. Sync after upstream changes. Check the user review, then sign in with the
   actual Google account and compare overview, each provider and Team Insights.
   Verify that another organisation's records remain absent.

## Reported empty workspace

The check for the reported member found a valid DataHub2 / Engineering membership.
Its Jira identity matched zero stored issues. Its calendar connection had no
team resource assignment, and no stored event listed the reported email as a
guest. The GitHub connection belonged to a different organisation and was
not assigned to this team.

After the account owner confirmed the Jira candidate, the identity was corrected
and BACK1 was assigned to Engineering with explicit approval. The member's live
workspace then showed the two assigned issues. Calendar linking remains a separate
step. The selected policy continues to show personal events only.

The admin review found a manager with one visible calendar event, one member
with no provider identity mappings, and the corrected member with two Jira
issues. GitHub repositories still need team assignments. Confirm real provider
logins before replacing placeholder identities. A calendar resource ID is not
a person's organiser or attendee email.

## Editable administration fields

Organisation names, team names, user names and sign-in emails can be edited.
Changing a sign-in email revokes existing sessions and requires a fresh Google
identity binding. Roles can be changed per team and memberships can be removed.
Use Edit assignment and Edit identity to replace mappings atomically. Connection
editing prefills provider configuration and requires the token again.

Database IDs, organisation ownership of existing linked objects, sync history and
provider-derived records are preserved. Edit issues and events in their provider,
then sync. Moving a connected source between organisations requires a deliberate
data and permission migration.
