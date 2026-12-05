# Changelog

## 2026-12-05

- Site settings now name the hosted project. Account signup stays off, and the local account mock accepts only people 18 or older.
- Saved access rules reject individual donor files and PACER, and a deletion removes the account while keeping an anonymous terms receipt. Text alerts are not sent.
- Signed-in search, saved searches, and API keys stay off. Donor names and private individuals are not indexed, and prices are not shown.
- Account tables, row policies, and edge functions are in the repo for a later Supabase CLI apply. They are not turned on, and no server secret is stored.
