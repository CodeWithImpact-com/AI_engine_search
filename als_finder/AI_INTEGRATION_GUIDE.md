# AI Integration Guide for ALS Search Dashboard

## Quick Answer: Tokens & Costs

**No, tokens aren't how you "access" APIs.** Here's the correct model:

1. **Get an API Key** from OpenAI (free account, then pay-as-you-go)
2. **Upload the key** to your app/server
3. **Make requests** to OpenAI's API
4. **Pay per token used** (input + output tokens are billed separately)

---

## Understanding Tokens

**What is a token?**
- Roughly 4 characters = 1 token
- "SOD1 TARDBP" = 3 tokens
- Full paragraph = 50-100 tokens

**Example cost breakdown:**
```
Query: "Find synonyms for SOD1" (20 tokens)
Response: "SOD1, Cu/Zn superoxide dismutase, superoxide dismutase 1..." (80 tokens)
Total: 100 tokens

Cost with GPT-4o mini: 100 tokens × ($0.15 / 1M input tokens) = $0.000015
Cost for 1,000 searches: ~$0.015 (less than 2 cents!)
Cost for 100,000 searches: ~$1.50
```

---

## OpenAI API Pricing (2026)

| Model | Input Cost | Output Cost | Best For |
|-------|-----------|-----------|----------|
| **GPT-4o mini** | $0.15/1M tokens | $0.60/1M tokens | **RECOMMENDED** - Cheapest, good quality |
| GPT-4o | $2.50/1M tokens | $10/1M tokens | Complex tasks, better reasoning |
| GPT-4 Turbo | $10/1M tokens | $30/1M tokens | Highest quality (overkill for your use) |

**Bottom line:** Use **GPT-4o mini** for cost efficiency. It's 10-100x cheaper than alternatives.

---

## Step 1: Get an OpenAI API Key

1. **Go to** https://platform.openai.com
2. **Sign up** (free account)
3. **Go to API Keys** section
4. **Create new secret key** (save it securely!)
5. **Copy the key** - you'll need it for the app

**DO NOT share this key publicly!** It's like a credit card number.

---

## Step 2: Adding AI Features to the Dashboard

The updated app now includes:

### Feature 1: Query Enhancement with Synonyms
```
User enters: "SOD1"
AI suggests: "SOD1 Cu/Zn-superoxide dismutase superoxide dismutase 1"
Enables broader searches across different naming conventions
```

### Feature 2: Paper Summaries
```
AI converts: Long abstract → Plain-English 1-2 sentence summary
Makes results more digestible for researchers
```

### Feature 3: Cost Calculator
In the sidebar, you can:
- Estimate monthly costs
- Switch between GPT-4o mini and GPT-4o
- See token projections

---

## Step 3: Running the Updated Dashboard

### Install dependencies:
```bash
pip install -r requirements.txt
```

Note: This now includes `openai>=1.0`

### Run the app:
```bash
streamlit run app.py
```

### Configure API key:
1. Open the app
2. In the **left sidebar**, paste your OpenAI API key
3. Enable AI features (they're optional - app works without them)

---

## Step 4: Deploying to Your Team

### Option A: Streamlit Cloud (Easiest for Small Groups)

1. **Push code to GitHub**
2. **Go to** https://streamlit.io/cloud
3. **Deploy** your repository
4. **Add secrets** in deployment settings:
   ```
   OPENAI_API_KEY = your_key_here
   ```
5. Share the URL with your team

**Cost:** Team members use YOUR API key quota (you pay)

### Option B: Self-Hosted (Docker)

Create `Dockerfile`:
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["streamlit", "run", "app.py", "--server.port=8501"]
```

Run:
```bash
docker build -t als-search .
docker run -p 8501:8501 -e OPENAI_API_KEY="your_key" als-search
```

### Option C: Per-User API Keys

Allow each team member to enter **their own** API key in the app:
```
Each person has their own OpenAI account
Each person pays for their own usage
You manage the shared code only
```

This is already built into the updated app! Users can paste their own keys.

---

## Cost Estimation Examples

### Scenario 1: Small Research Group (5 people)
**Assumptions:**
- 20 searches per person per week
- 2 AI features per search (summarize + synonym check)
- 100 searches total per week = ~400/month

**Cost:** $0.05/month for GPT-4o mini (essentially free)

### Scenario 2: Medium Lab (20 researchers)
**Assumptions:**
- 50 searches per person per week
- 3000 searches per month

**Cost:** $0.50-$1.50/month (depends on output length)

### Scenario 3: Large Institute (100+ users)
**Assumptions:**
- 20,000 searches per month

**Cost:** $3-$10/month

---

## Built-In Features

Your updated dashboard now has:

1. **API Key Configuration** (sidebar)
   - Securely enter your key
   - No hardcoding needed

2. **Cost Calculator** (sidebar)
   - Slide to estimate monthly usage
   - See costs for both GPT-4o mini and GPT-4o
   - Plan your budget

3. **Query Enhancement**
   - Button to expand queries with synonyms
   - Uses AI to find gene name aliases

4. **Paper Summaries**
   - Expandable sections for each paper
   - One-click AI summary generation
   - Great for quick literature review

5. **Dataset Descriptions**
   - AI summaries of GEO dataset metadata
   - Helps understand what each dataset contains

---

## Troubleshooting

### "API key is invalid"
- **Check:** Did you copy the full key? (starts with `sk-`)
- **Check:** Is it a **secret key** (not an organization key)?
- **Check:** Does your account have billing enabled?

### "Rate limit exceeded"
- You've hit OpenAI's rate limit (too many requests)
- Wait a few seconds and try again
- For large-scale use, contact OpenAI for higher limits

### "No module named 'openai'"
```bash
pip install openai
```

### Costs are higher than expected
- Check **how many summaries** you're generating
- Longer abstracts = more output tokens = higher cost
- Consider limiting to 5 results per search

---

## Next Steps for Your Team

1. **Get API keys** for each person (or share one account)
2. **Set a budget** with OpenAI (prevents runaway costs)
3. **Test the features** in the dashboard
4. **Monitor usage** at https://platform.openai.com/account/usage
5. **Iterate** - ask team: which AI features are most useful?
6. **Consider alternatives** later (HuggingFace, custom models) if costs grow

---

## Questions Your Team Might Ask

### "How do I set a budget?"
Go to OpenAI → Billing → Usage Limits → Set a cap

### "Can we use free credits?"
OpenAI gives $5 free credits to new accounts (expires after 3 months)

### "What if we want cheaper options?"
Consider:
- **HuggingFace API** (~$0.0001-0.001 per inference)
- **Open-source models** (free but slower)
- **Anthropic Claude API** (similar pricing to OpenAI)

### "Do we need to train our own model?"
Not yet. Start with OpenAI API. If costs become prohibitive (>$1000/month), then consider training.

### "Can I track who's using what?"
Yes, if you share an API key and use user_id parameter in requests. OpenAI provides analytics.

---

## Security Notes

1. **Never commit API keys** to GitHub
2. **Use environment variables** or Streamlit secrets
3. **Rotate keys regularly** if compromised
4. **Set spending limits** on your OpenAI account
5. **Use separate keys** for dev/prod if possible

---

## Monitoring & Analytics

Once deployed, monitor at:
- **https://platform.openai.com/account/usage** (cost dashboard)
- **https://platform.openai.com/account/api-keys** (key management)

Track:
- Total tokens used
- Cost per day/month
- Which features are most used

This will help you pitch ROI to stakeholders!

---

## Further Customization Ideas

Your team might want:

1. **Fine-tuned models** (custom training on ALS literature)
   - Cost: ~$0.00003/token instead of $0.0015/token
   - Setup: ~1 week
   - Break-even: ~50,000 searches

2. **Caching** (avoid re-querying same papers)
   - Save summaries to database
   - Instant results for team members
   - 90% cost reduction

3. **Batch processing** (run summaries overnight)
   - 50% cheaper with OpenAI Batch API
   - Good for large literature reviews

4. **Custom prompts** (better results for ALS research)
   - Work with domain experts to craft prompts
   - Iterate based on team feedback

---

## Support & Resources

- **OpenAI Docs:** https://platform.openai.com/docs
- **Streamlit Docs:** https://docs.streamlit.io
- **Questions?** Check the sidebar in the app for cost estimates and token info

Good luck! 🚀
