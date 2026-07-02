import os
import json
from datetime import datetime
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

claude = Anthropic()
CURRENT_DATE = datetime.now().strftime("%B %d, %Y")

# --- KNOWLEDGE BASE ---
# In production this would be a RAG pipeline over your full docs.
# For today this simulates a savings app knowledge base.
KNOWLEDGE_BASE = """
# SaveSmart App Knowledge Base

## Account & Onboarding
- To create an account, download the app and sign up with your email or Google account
- During onboarding you'll be asked for your location and household size
- Bank connection is optional and can be added later under Settings > Connections
- To connect your bank we use Plaid, a secure third party bank aggregator
- Your data is encrypted and never sold to third parties

## Notifications & Recommendations
- Notifications are sent based on your location, calendar, and spending patterns
- You can adjust notification frequency under Settings > Notifications
- Recommendations are generated daily and refresh every 24 hours
- If a recommendation seems wrong, tap the thumbs down icon to give feedback
- Location must be enabled for gas and grocery recommendations to work

## Subscription & Billing
- SaveSmart costs $9.99/month or $79.99/year
- You can cancel anytime under Settings > Subscription
- Refunds are available within 7 days of any charge
- Family plans for up to 5 members are available at $14.99/month
- Payment methods accepted: all major credit cards and Apple/Google Pay

## Savings Tracking
- Your total savings are tracked automatically when you tap "I did this" on a recommendation
- You can manually add savings under Savings > Add Manual Entry
- Monthly savings reports are emailed on the 1st of each month
- The savings dashboard shows estimated vs confirmed savings

## Technical Issues
- If the app crashes, force close and reopen it
- For login issues, use the "Forgot Password" link on the login screen
- Clear app cache under Settings > Advanced > Clear Cache
- App requires iOS 15+ or Android 10+

## Privacy & Data
- You can delete your account and all data under Settings > Account > Delete Account
- We never share your data with advertisers
- Bank connection can be revoked at any time under Settings > Connections
- Location data is only used to generate local recommendations
"""


# --- STEP 1: Attempt to answer from knowledge base ---
def attempt_answer(user_message, conversation_history):
    messages = conversation_history + [{
        "role": "user",
        "content": user_message
    }]

    response = claude.messages.create(
        model="claude-opus-4-7",
        max_tokens=1024,
        system=f"""You are a helpful customer support agent for SaveSmart, a money-saving app.
Today is {CURRENT_DATE}.

Use the knowledge base below to answer user questions.

{KNOWLEDGE_BASE}

Rules:
1. Answer clearly and specifically using ONLY the knowledge base above
2. If the answer is clearly in the knowledge base, answer confidently
3. If the question is about anything NOT covered in the knowledge base, you MUST set needs_escalation to true
4. Questions about negotiating bills, rent, investments, or anything outside the app itself must be escalated
5. Never make up information not in the knowledge base
6. Be warm, helpful, and concise

At the end of every response, add a JSON block on a new line:
{{"confidence": "high|medium|low", "needs_escalation": true|false, "reason": "why escalation needed or empty string"}}""",
        messages=messages
    )

    full_response = response.content[0].text

    # Parse confidence and escalation flag
    try:
        json_start = full_response.rfind("{")
        json_end = full_response.rfind("}") + 1
        if json_start != -1 and json_end > json_start:
            json_str = full_response[json_start:json_end]
            meta = json.loads(json_str)
            answer = full_response[:json_start].strip()
        else:
            meta = {"confidence": "low", "needs_escalation": True, "reason": "Could not parse response"}
            answer = full_response
    except json.JSONDecodeError:
        meta = {"confidence": "low", "needs_escalation": True, "reason": "Could not parse response"}
        answer = full_response

    return answer, meta


# --- STEP 2: Escalation ---
def escalate_to_human(user_message, conversation_history, reason):
    # Build conversation summary for human agent
    summary_response = claude.messages.create(
        model="claude-opus-4-7",
        max_tokens=512,
        system="Summarize this customer support conversation in 2-3 sentences for a human agent.",
        messages=[{
            "role": "user",
            "content": f"Conversation:\n{json.dumps(conversation_history, indent=2)}\n\nLatest message: {user_message}"
        }]
    )

    summary = summary_response.content[0].text

    escalation_ticket = {
        "ticket_id": f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "timestamp": datetime.now().isoformat(),
        "reason": reason,
        "summary": summary,
        "conversation": conversation_history,
        "latest_message": user_message,
        "status": "open"
    }

    # Save to escalation log
    log_file = "escalation_log.json"
    existing = []
    if os.path.exists(log_file):
        with open(log_file, "r") as f:
            try:
                existing = json.load(f)
            except json.JSONDecodeError:
                existing = []

    existing.append(escalation_ticket)

    with open(log_file, "w") as f:
        json.dump(existing, f, indent=2)

    return escalation_ticket


# --- STEP 3: Log all conversations ---
def log_conversation(session_id, user_message, answer, meta):
    log_file = "conversation_log.json"
    existing = []

    if os.path.exists(log_file):
        with open(log_file, "r") as f:
            try:
                existing = json.load(f)
            except json.JSONDecodeError:
                existing = []

    existing.append({
        "session_id": session_id,
        "timestamp": datetime.now().isoformat(),
        "user_message": user_message,
        "answer": answer,
        "confidence": meta.get("confidence"),
        "escalated": meta.get("needs_escalation", False)
    })

    with open(log_file, "w") as f:
        json.dump(existing, f, indent=2)


# --- STEP 4: Main support handler ---
def handle_support_message(user_message, conversation_history, session_id):
    # Attempt to answer
    answer, meta = attempt_answer(user_message, conversation_history)

    # Log the interaction
    log_conversation(session_id, user_message, answer, meta)

    # Escalate if needed
    escalation = None
    if meta.get("needs_escalation", False):
        escalation = escalate_to_human(
            user_message,
            conversation_history,
            meta.get("reason", "Unknown reason")
        )

    return answer, meta, escalation