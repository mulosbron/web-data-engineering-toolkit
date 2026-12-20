# Social platform data

Social data is mostly personal data on platforms with strict terms. Choose the narrowest official route that answers the question.

## Order of routes

- **Your own accounts:** platform analytics, data exports and official APIs.
- **Official public APIs:** YouTube Data API, the X API, Reddit API, Mastodon and Bluesky endpoints. Read the rules for storage and reuse.
- **Embeds and single public posts:** for citing a few items.
- **Licensed providers or Actors:** for public data at scale, after a review of terms and privacy.

Private groups, closed profiles, follower lists of private individuals and login-only pages are outside the scope of this toolkit, also when a tool offers them.

## Fields that are usually enough

| Question | Collect | Leave out |
|---|---|---|
| Which topics work? | Post ID, date, format, text topic, counts | Names of commenters |
| Is this creator a fit? | Public business profile, post counts, engagement, language | Private life, location history |
| What do people say about us? | Text, date, platform, sentiment | User identity, unless you reply |
| Which hashtags matter? | Tag, count, sample posts | Profiles behind the posts |

Replace user IDs with keyed hashes when you only need to count different people.

## Comparable numbers

- Engagement rate needs a stated formula. Engagement by followers and engagement by views are not comparable.
- Counts grow with age. Compare posts of similar age, or use a fixed window such as the first seven days.
- Use medians. One viral post changes an average.
- Follower counts include inactive and bought accounts. Look at comments, steady growth and views together, and call a suspicion a suspicion.
- Platforms count a view differently. Do not add views across platforms.

## Creator review

Check audience language and region, posting rhythm, median views, the share of sponsored posts, the quality of comments and brand safety. Write down evidence for each point with a link, and let a person decide.

## Single posts

Ask for the URL and read the public page or an embed endpoint. For X posts, community services such as ADHX return a post as JSON at `https://adhx.com/api/share/tweet/<username>/<status-id>`. It is a third party: it sees which post you requested, and it may be incomplete or go offline.

## Third-party tools with account access

Some command-line tools and APIs can read and also act on X or LinkedIn.

- Automated use can break the platform's terms and cost the user their account. Say so before the first use.
- The user connects the account. Do not handle the password or copy session cookies.
- Read operations need a limit and a cost estimate. Ask before bulk extraction.
- Posting, messaging, liking, following and sending connection requests need a confirmation for each action, with the exact text and recipient.
- Check the returned `success` field or exit code. A command that ran is not a message that was sent.

## Report

Name the platforms, period, number of items, sampling method and known blind spots. Public posts show those who post, not the whole population.
