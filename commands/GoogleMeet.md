Load the Google Meet LLM-based call status classification context — architecture, Claude API integration, phased approach, codebase changes for the chatbot IVC pipeline.

## Google Meet - LLM-Based Call Status Classification

### Overview

Automated call outcome classification for the Google Meet IVC pipeline. After OnCore returns the transcript, an LLM (Claude API) analyzes transcript + call metadata to determine call status — replacing/augmenting manual ops review.

**Statuses:**
- `SUCCESSFUL_CONSULTATION`
- `DOCTOR_NO_SHOW`
- `PATIENT_NO_SHOW`
- `EARLY_DISCONNECT`
- `AMBIGUOUS`

---

### Architecture

**Current Pipeline (Before):**
```
Recording (MP3) → OnCore Transcription (SQS) → PostCallData → Ops manual review
```

**New Pipeline (After - Phase 1):**
```
Recording (MP3)
      |
      v
OnCore Transcription (existing via SQS - IVR_QUEUE_ONCORE_URL)
      |
      v
CallStatusClassificationService (NEW)
      |
      +---> Claude API / LLM Prompt
      |
      v
Status + Confidence Score + Reasoning
      |
      +--- HIGH confidence ---> Auto-set PostCallData.callResult
      |
      +--- LOW/MEDIUM confidence ---> Flag for ops review
```

**Integration Point:**
```
IVRV2ServiceImpl
      |
      v
OnCore Queue (existing) ──> Transcription result
      |
      v
LLM Classification (new) ──> Status determination
      |
      v
Update PostCallData.callResult with status
```

---

### Two Approaches

#### Approach 1: LLM-Based Classification (Recommended to Start)

Use Claude API directly on the transcript. **No training data needed — works immediately.**

```
Recording (MP3) → OnCore Transcription → Claude API / LLM Prompt → Status + Confidence + Reasoning
```

**Prompt Structure:**
```
You are analyzing a telemedicine consultation recording transcript.
Determine the call outcome status from the following options:
- SUCCESSFUL_CONSULTATION
- DOCTOR_NO_SHOW
- PATIENT_NO_SHOW
- EARLY_DISCONNECT
- AMBIGUOUS

Transcript:
{transcript_text}

Call metadata:
- Scheduled time: {start_time}
- Duration: {duration}
- Doctor name: {doctor_name}
- Patient name: {patient_name}

Respond with:
1. status: one of the above
2. confidence: HIGH / MEDIUM / LOW
3. reasoning: one line explanation
```

**Pros:** No training data needed, handles edge cases well, easy to iterate on prompt, outputs reasoning for ops verification
**Cons:** API cost per call, latency (~2-5 seconds per classification)

#### Approach 2: Trained Classification Model (For Scale)

Once enough labeled data exists (ops team's past decisions), train a dedicated model.

**Step 1: Collect Labeled Data**
```
training_data:
  transcript_text  | duration | speakers |  status
  "Hello, I'm..."  | 420s     | 2        | SUCCESS
  "Is anyone..."   | 65s      | 1        | DOC_NOSHOW
  ""               | 12s      | 0        | AMBIGUOUS
```

**Step 2: Feature Engineering**
```python
features = {
    "transcript_length": len(transcript),
    "speaker_count": detect_speakers(audio),
    "call_duration_seconds": duration,
    "silence_ratio": silence_time / total_time,
    "doctor_name_mentioned": "dr" in transcript.lower(),
    "medical_terms_count": count_medical_terms(transcript),
    "waiting_phrases_count": count_phrases(transcript, WAITING_PHRASES),
    "resolution_phrases_count": count_phrases(transcript, CLOSING_PHRASES),
    "transcript_sentiment": sentiment_score(transcript),
}
```

**Step 3: Train** — XGBoost/Random Forest for structured features, or fine-tuned BERT/DistilBERT for text classification.

**Pros:** Fast inference (<100ms), no per-call API cost, can run on-premise
**Cons:** Needs labeled training data (min ~500-1000 per class), needs retraining as patterns evolve

---

### Recommended Phased Approach

```
Phase 1 (Now)                    Phase 2 (With data)
-----------------                -------------------

Recording                        Recording
    |                                |
    v                                v
OnCore Transcript                OnCore Transcript + Audio Features
    |                                |
    v                                v
LLM (Claude API)                 Trained ML Model (XGBoost/BERT)
    |                                |
    v                                v
Status + Confidence              Status + Confidence
    |                                |
    +-- HIGH confidence -->          +---> Auto-set status
    |   Auto-set status
    |
    +-- LOW/MEDIUM confidence -->
        Flag for ops review
```

**Phase 1:** LLM on transcript immediately. HIGH confidence auto-sets status. LOW/MEDIUM goes to ops for review. Also generates labeled data for Phase 2.

**Phase 2:** Once enough labeled examples from Phase 1 (ops corrections + auto-approved results), train a dedicated model that's faster and cheaper.

**Phase 2 Transition Thresholds:**
| Metric | Threshold |
|---|---|
| Total labeled examples | >= 2000 |
| Examples per class | >= 300 |
| LLM accuracy vs ops decisions | Tracked for 4+ weeks |
| Cost of LLM calls/month | Exceeds model hosting cost |

---

### Codebase Changes Summary

| Component | Change |
|---|---|
| **New service class** | `CallStatusClassificationService` — takes transcript + metadata, calls LLM, returns status |
| **IVRV2ServiceImpl** | After OnCore response, invoke the classification service |
| **PostCallData entity** | Populate `callResult` and `disposition` with ML-determined status |
| **New field (optional)** | `classificationConfidence` on `PostCallData` to track HIGH/MEDIUM/LOW |
| **Config** | Claude API key in application properties |

---

### CallStatusClassificationService

**Location:** `src/main/java/.../service/classification/CallStatusClassificationService.java`

```java
package com.onsurity.chatbot.service.classification;

import com.onsurity.chatbot.dto.CallClassificationResult;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;
import org.springframework.http.*;

import java.util.Map;
import java.util.List;

@Service
public class CallStatusClassificationService {

    @Value("${claude.api.key}")
    private String claudeApiKey;

    @Value("${claude.api.url:https://api.anthropic.com/v1/messages}")
    private String claudeApiUrl;

    @Value("${claude.api.model:claude-sonnet-4-20250514}")
    private String claudeModel;

    private static final String SYSTEM_PROMPT = """
        You are analyzing a telemedicine consultation recording transcript.
        Determine the call outcome status from the following options:
        - SUCCESSFUL_CONSULTATION
        - DOCTOR_NO_SHOW
        - PATIENT_NO_SHOW
        - EARLY_DISCONNECT
        - AMBIGUOUS

        Rules:
        - SUCCESSFUL_CONSULTATION: Both doctor and patient engaged in medical discussion.
          Look for greetings, medical questions, prescriptions, follow-up instructions.
        - DOCTOR_NO_SHOW: Patient is present/waiting but doctor never joins or speaks.
          Look for one-sided waiting, "is anyone there", silence.
        - PATIENT_NO_SHOW: Doctor is present/waiting but patient never joins or speaks.
          Similar to above but from doctor's side.
        - EARLY_DISCONNECT: Both joined but call ended abruptly before meaningful consultation.
          Very short duration, incomplete discussion, "can you hear me" with no resolution.
        - AMBIGUOUS: Cannot determine from transcript alone. Empty transcript, garbled audio,
          or conflicting signals.

        Respond ONLY in this exact JSON format:
        {
          "status": "<one of the above>",
          "confidence": "<HIGH|MEDIUM|LOW>",
          "reasoning": "<one line explanation>"
        }
        """;

    private final RestTemplate restTemplate = new RestTemplate();

    public CallClassificationResult classify(
            String transcriptText,
            String startTime,
            int duration,
            String doctorName,
            String patientName
    ) {
        String userMessage = buildUserMessage(transcriptText, startTime, duration, doctorName, patientName);

        Map<String, Object> requestBody = Map.of(
            "model", claudeModel,
            "max_tokens", 256,
            "system", SYSTEM_PROMPT,
            "messages", List.of(
                Map.of("role", "user", "content", userMessage)
            )
        );

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("x-api-key", claudeApiKey);
        headers.set("anthropic-version", "2023-06-01");

        HttpEntity<Map<String, Object>> entity = new HttpEntity<>(requestBody, headers);

        try {
            ResponseEntity<Map> response = restTemplate.exchange(
                claudeApiUrl, HttpMethod.POST, entity, Map.class
            );
            return parseResponse(response.getBody());
        } catch (Exception e) {
            return new CallClassificationResult("AMBIGUOUS", "LOW",
                "LLM classification failed: " + e.getMessage());
        }
    }

    private String buildUserMessage(String transcript, String startTime, int duration, String doctorName, String patientName) {
        return String.format("""
            Transcript:
            %s

            Call metadata:
            - Scheduled time: %s
            - Duration: %d seconds
            - Doctor name: %s
            - Patient name: %s
            """,
            transcript != null ? transcript : "(empty transcript)",
            startTime, duration, doctorName, patientName
        );
    }

    private CallClassificationResult parseResponse(Map responseBody) {
        try {
            List<Map<String, Object>> content = (List<Map<String, Object>>) responseBody.get("content");
            String text = (String) content.get(0).get("text");
            com.fasterxml.jackson.databind.ObjectMapper mapper = new com.fasterxml.jackson.databind.ObjectMapper();
            Map<String, String> result = mapper.readValue(text, Map.class);
            return new CallClassificationResult(
                result.getOrDefault("status", "AMBIGUOUS"),
                result.getOrDefault("confidence", "LOW"),
                result.getOrDefault("reasoning", "No reasoning provided")
            );
        } catch (Exception e) {
            return new CallClassificationResult("AMBIGUOUS", "LOW", "Failed to parse LLM response");
        }
    }
}
```

---

### CallClassificationResult DTO

**Location:** `src/main/java/.../dto/CallClassificationResult.java`

```java
package com.onsurity.chatbot.dto;

public class CallClassificationResult {

    private String status;       // SUCCESSFUL_CONSULTATION, DOCTOR_NO_SHOW, etc.
    private String confidence;   // HIGH, MEDIUM, LOW
    private String reasoning;    // One-line explanation

    public CallClassificationResult(String status, String confidence, String reasoning) {
        this.status = status;
        this.confidence = confidence;
        this.reasoning = reasoning;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getConfidence() { return confidence; }
    public void setConfidence(String confidence) { this.confidence = confidence; }
    public String getReasoning() { return reasoning; }
    public void setReasoning(String reasoning) { this.reasoning = reasoning; }

    public boolean isHighConfidence() {
        return "HIGH".equalsIgnoreCase(confidence);
    }

    public boolean requiresOpsReview() {
        return !isHighConfidence();
    }
}
```

---

### IVRV2ServiceImpl Integration

Insert after OnCore returns the transcript:

```java
@Autowired
private CallStatusClassificationService classificationService;

private void classifyAndUpdateCallStatus(PostCallData postCallData, String transcriptText) {
    CallClassificationResult result = classificationService.classify(
        transcriptText,
        postCallData.getStartTime(),
        postCallData.getDuration(),
        postCallData.getDoctorName(),
        postCallData.getPatientName()
    );

    postCallData.setCallResult(result.getStatus());
    postCallData.setClassificationConfidence(result.getConfidence());
    postCallData.setClassificationReasoning(result.getReasoning());

    if (result.isHighConfidence()) {
        postCallData.setDisposition(result.getStatus());
        postCallData.setAutoClassified(true);
        log.info("Auto-classified call {} as {} (HIGH confidence): {}",
            postCallData.getCallId(), result.getStatus(), result.getReasoning());
    } else {
        postCallData.setAutoClassified(false);
        postCallData.setFlaggedForReview(true);
        log.info("Flagged call {} for ops review. LLM says {} ({} confidence): {}",
            postCallData.getCallId(), result.getStatus(),
            result.getConfidence(), result.getReasoning());
    }

    postCallDataRepository.save(postCallData);
}
```

---

### PostCallData Entity Update

New fields:
```java
@Column(name = "classification_confidence")
private String classificationConfidence;  // HIGH, MEDIUM, LOW

@Column(name = "classification_reasoning")
private String classificationReasoning;   // One-line explanation from LLM

@Column(name = "auto_classified")
private Boolean autoClassified = false;   // true if HIGH confidence auto-set

@Column(name = "flagged_for_review")
private Boolean flaggedForReview = false;  // true if LOW/MEDIUM needs ops review
```

**DB Migration:**
```sql
ALTER TABLE post_call_data ADD COLUMN classification_confidence VARCHAR(10);
ALTER TABLE post_call_data ADD COLUMN classification_reasoning TEXT;
ALTER TABLE post_call_data ADD COLUMN auto_classified BOOLEAN DEFAULT FALSE;
ALTER TABLE post_call_data ADD COLUMN flagged_for_review BOOLEAN DEFAULT FALSE;
```

---

### Configuration

**application.properties:**
```properties
claude.api.key=${CLAUDE_API_KEY}
claude.api.url=https://api.anthropic.com/v1/messages
claude.api.model=claude-sonnet-4-20250514
classification.auto-approve.enabled=true
classification.auto-approve.min-confidence=HIGH
```

| Variable | Description |
|---|---|
| `CLAUDE_API_KEY` | Anthropic API key for Claude |

---

### Enhanced Production Prompt

```
You are analyzing a telemedicine consultation recording transcript between a doctor and a patient on the Onsurity healthcare platform.

Determine the call outcome status from the following options:
- SUCCESSFUL_CONSULTATION: Both doctor and patient had a meaningful medical discussion. Evidence includes medical history discussion, symptom analysis, diagnosis, prescription, or follow-up planning.
- DOCTOR_NO_SHOW: The patient joined/waited but the doctor never participated. Evidence includes patient-only speech, waiting phrases, no medical discussion.
- PATIENT_NO_SHOW: The doctor joined/waited but the patient never participated. Evidence includes doctor-only speech, waiting for patient.
- EARLY_DISCONNECT: Both parties joined but the call ended before a meaningful consultation could occur. Very short interaction, technical issues, "can you hear me" loops, call drops.
- AMBIGUOUS: Cannot reliably determine the outcome. Empty transcript, garbled content, or conflicting signals.

Important context:
- Calls are scheduled for 30-minute slots
- Calls under 60 seconds with no medical discussion are likely EARLY_DISCONNECT or NO_SHOW
- Empty transcripts with non-zero duration may indicate audio-only issues, classify as AMBIGUOUS
- If the transcript contains medical discussion from both parties, it's SUCCESSFUL regardless of duration

Transcript:
{transcript_text}

Call metadata:
- Scheduled time: {start_time}
- Actual duration: {duration} seconds
- Doctor name: {doctor_name}
- Patient name: {patient_name}

Respond ONLY in this exact JSON format (no markdown, no extra text):
{
  "status": "<one of the five options above>",
  "confidence": "<HIGH|MEDIUM|LOW>",
  "reasoning": "<one line explanation of your determination>"
}
```

**Confidence Guidelines:**
| Confidence | When to Use |
|---|---|
| **HIGH** | Clear transcript with obvious signals (both speakers + medical discussion, or clearly one speaker waiting) |
| **MEDIUM** | Short or somewhat ambiguous transcript but leans toward one status |
| **LOW** | Empty, garbled, very short transcript, or conflicting signals |

---

### Confidence-Based Routing

```
                    LLM Classification Result
                            |
                            v
                    +---------------+
                    | Confidence?   |
                    +-------+-------+
                            |
               +------------+------------+
               |            |            |
               v            v            v
            HIGH         MEDIUM         LOW
               |            |            |
               v            v            v
         Auto-set      Flag for      Flag for
         callResult    ops review    ops review
               |            |            |
               v            v            v
         Log as         Send alert   Send alert
         auto-approved  to ops       to ops with
                        dashboard    priority
```

**Ops Review Query:**
```sql
SELECT call_id, call_result, classification_confidence, classification_reasoning,
       duration, doctor_name, patient_name, created_at
FROM post_call_data
WHERE flagged_for_review = TRUE AND auto_classified = FALSE
ORDER BY created_at DESC;
```

---

### Testing Strategy

```java
@Test
void testSuccessfulConsultationClassification() {
    String transcript = "Doctor: Hello, how are you feeling today? " +
        "Patient: I've been having headaches for the past week. " +
        "Doctor: Let me prescribe some medication...";
    CallClassificationResult result = classificationService.classify(
        transcript, "2026-03-13T08:00:00Z", 420, "Dr. Smith", "John Doe");
    assertEquals("SUCCESSFUL_CONSULTATION", result.getStatus());
    assertEquals("HIGH", result.getConfidence());
}

@Test
void testDoctorNoShowClassification() {
    String transcript = "Patient: Hello? Is anyone there? " +
        "Patient: I've been waiting for 10 minutes...";
    CallClassificationResult result = classificationService.classify(
        transcript, "2026-03-13T08:00:00Z", 65, "Dr. Smith", "John Doe");
    assertEquals("DOCTOR_NO_SHOW", result.getStatus());
}

@Test
void testEmptyTranscriptClassification() {
    CallClassificationResult result = classificationService.classify(
        "", "2026-03-13T08:00:00Z", 12, "Dr. Smith", "John Doe");
    assertEquals("AMBIGUOUS", result.getStatus());
    assertEquals("LOW", result.getConfidence());
}
```

---

### Dependencies

```gradle
// RestTemplate already available via Spring Web
// For Phase 2 (when needed):
// implementation 'ai.djl:api:0.25.0'
// implementation 'ai.djl.huggingface:tokenizers:0.25.0'
```
