# MDP TPA API reference — "TPA API Guide: Consultation to Treatment" (MDP, dated Oct 21, 2026)

Source: `~/Downloads/MDP-Documentation-New.pdf` (17 pages). Supersedes the older "MDP doc v1.2
Appendix C" for the flow and webhook lists. Everything below is what MDP's document says; lines marked
**[Onsurity note]** are ours, with their evidence.

## Core principle
The TPA (us) calls the APIs; MDP sends a webhook after **every** change. On each webhook the TPA reads
the latest data with `appointment_details` (appointment events) or `gettreatmentfortpa` (treatment
events). Webhooks are notifications, not the source of truth.

## Flow (5 TPA steps)
1. **Member** — `tpa_customer_and_dependent_details`; if not found, `enroll_tpa_customers`.
   Dependants via `add_dependant` / `del_dependant`.
2. **Clinic + slot** — `getclinicswithinradiusbypin` (pin) or `getclinicswithinradius` (lat/long);
   `list_clinic_with_slots`, `clinic_open_slots`.
3. **Consultation** — `new_appointment` (nothing extra). Then `appointment_details` on each webhook.
4. **Treatment** — on treatment webhooks, `gettreatmentfortpa`; approve each procedure with
   `update_authorised_procedure` (sets `inspays`), reject with `canceltreatmentprocedure_tpa`.
5. **Treatment appointment** — booked once procedures are approved, either
   - **5a** by the TPA: `clinic_open_slots` again for the SAME clinic, then `new_appointment` with
     `appointment_type: 2` and `tpa_appt_id: <consultation appointmentid>`, or
   - **5b** by the MDP CS team on the patient's behalf.
   Either way MDP sends `appointment/new`; call `appointment_details` with that appointmentid — its
   **`f_uniqueid` links the treatment visit to its consultation**.

Any time: `updateappointment` (reschedule/update), `cancel_appointment`. Optional:
`tpa_upload_prescription`.

## Base URLs (UAT, all POST)
| Family | URL | API selected by |
|---|---|---|
| TPAApi | `https://api-dev.mydentalpractice.in/TPAApi/<api name>` | path (form-data for member lookup) |
| PatronApi | `https://patron.mydentalplan.in/client/member/PatronApi/getclinicswithinradiusbypin` | path |
| mdpapi | `https://mdp2dev.mydentalplan.in/my_pms2/mdpapi/mdpapi` | `action` |
| opsTimingAPI | `https://mdp2dev.mydentalplan.in/my_pms2/mdpapi/opsTimingAPI` | `action` |
| appointmentAPI | `https://mdp2dev.mydentalplan.in/my_pms2/mdpapi/appointmentAPI` | `action` |

**[Onsurity note]** The guide does not mention an auth header. dental-service sends `X-Api-Key`
(not logged). The PatronApi host has no `dev` in it — confirm with MDP whether it is UAT or prod.

## APIs at a glance
| Step | API | Family | Used for |
|---|---|---|---|
| 1 | `tpa_customer_and_dependent_details` | TPAApi | member exists? → `memberid` (`result.id`), `patientid` |
| 1 | `enroll_tpa_customers` | TPAApi | enrol a new member |
| 1 | `add_dependant`, `del_dependant` | mdpapi | add / remove a dependant |
| 2 | `getclinicswithinradiusbypin` | PatronApi | clinics by pin code (10 per page) |
| 2 | `getclinicswithinradius` | mdpapi | clinics by lat/long |
| 2 | `list_clinic_with_slots`, `clinic_open_slots` | opsTimingAPI | clinic list; open slots of a clinic on a date |
| 3, 5a | `new_appointment` | appointmentAPI | consultation, or treatment with `appointment_type: 2` |
| 3, 5 | `appointment_details` | TPAApi | latest appointment after each webhook |
| 4 | `gettreatmentfortpa` | mdpapi | treatment + procedures + linked appointments |
| 4 | `update_authorised_procedure` | mdpapi | approve one procedure (`inspays`) |
| 4 | `canceltreatmentprocedure_tpa` | mdpapi | reject one procedure |
| any | `updateappointment` / `cancel_appointment` | mdpapi / appointmentAPI | reschedule / cancel |
| opt | `tpa_upload_prescription` | mdpapi | upload a prescription against an appointment |

## Step 1 — Member
**tpa_customer_and_dependent_details** (form-data) `{customer_ref: <mobile>, company_code}`
- found: `{"status":1,"result":{"id":"57950","patientmember":"TPATPA00057950","patientid":"77585",…,"status":"Enrolled","company_code":…,"hmoplan_code":…,"dependants":[{"id":"77586","relation":"Daughter","tpa_identifier":…}]}}`
- not found: `{"status":0,"message":"error","result":""}` → enrol.

**[Onsurity note]** The guide's examples use `company_code: TPA_DEMO`. QA dental-service sends
`company_code: Onsurity` / `plan_code: Onsurity` (verified from dental QA logs after #62, Oct 2026).
The guide says to get both codes from the MDP IT team.

**enroll_tpa_customers** — `company_code, plan_code, first_name, middle_name, last_name, gender,
dob (dd-MM-yyyy), mobile_number, email, address1-3, city, state, pincode, is_send_welcome_letter,
employeeID, CorporateId, tpa_identifier, dependants[{fname,mname,lname,depdob (dd/MM/yyyy),relation,gender,tpa_identifier}]`.
Responses: `status 1` "User enrolled successfully." / "User updated successfully."; `status 0`
"User already exist", "Required field cannot be empty", "Invalid plan code", "Invalid company code".

**add_dependant** `{action, patientmember:"TPATPA…", dependants:[{fname,lname,depdob,relation,gender,tpa_identifier}]}`
→ `{"result":"success","message":"Dependant(s) added to TPATPA…","dep_id":74547}`.
**del_dependant** `{action, patientmember, dependants:[{dependantid}]}` (ids from the member lookup).

## Step 2 — Clinics and slots
**getclinicswithinradiusbypin** `{pin, place:"", radius:4, unit:"km", current_page_count:1}` →
`total_pages_count:"1,2,3"`, `total_clinic_count`, `result.clnlist_pg[]` with `available, distance,
name, providername, provider ("P12062"), providerid, clinicid, practiceaddress, city, pin, latitude,
longitude, primary_clinic`. Use `clinicid` + `providerid` to book.

**getclinicswithinradius** `{action, originlat, originlong, radius, unit}` → `clnlist[]` (same fields).

**list_clinic_with_slots** `{action, date:""}` (empty date = all providers/clinics) → array of
providers `{providerid, providername, providerCode, provider_experience, qualification, clinics:[{clinic_id:"CLN3514", clinic_name, clinic_address, city, state, pin, latitude, longitude, gps_location, allows_same_day_appointment:"F", slots:[]}]}`.

**clinic_open_slots** `{action, clinic_id:3514, date:"YYYY-MM-DD"}` →
`{"result":"success","status":"open","timings":[{"from_time":"10:00","to_time":"10:15"},…]}`
(15-minute slots). Call again before booking a treatment appointment.

## Step 3 — Appointments
**new_appointment** (appointmentAPI)
- Required: `action, providerid, clinicid, memberid, patientid, appointment_start ("dd/MM/yyyy HH:mm")`
- Optional: `duration` (default 30), `complaint`, `notes`, `cell`
- Treatment only: `appointment_type` (1 consultation, 2 treatment), `tpa_appt_id` (consultation appointmentid)
- Response: `{"result":"success","appointmentid":49452,"appointment_ref":49452,"appointment_start":…,"dob","cell","email"}` — `appointment_ref` is the reference for later questions.

**updateappointment** (mdpapi) `{action, providerid, clinicid, appointmentid, startdt:"dd/MM/yyyy HH:mm", duration, providernotes, complaint, status:"Open", treatmentid:0}`
→ "Appointment updated successfully".

**cancel_appointment** (appointmentAPI) `{action, providerid, appointmentid, notes}` → "Appointment cancelled successfully".

**appointment_details** (TPAApi) `{appointmentid:"49452"}` → `result[0]` with `id, f_uniqueid,
f_patientname, f_start_time, f_end_time, f_duration, f_status ("Open"…), f_location, provider,
doctor, clinicid, clinic_ref, clinic_name, gps_location, patientmember, patient, membercode, cell,
dob, gender, docname, provname, remarks, is_active, created_on, modified_on`.

## Step 4 — Treatment (all mdpapi, API in `action`)
**gettreatmentfortpa** `{action, treatmentid}` → array with `treatmentid, treatment ("TRTPA…"),
tpa_reference_id, status, treatmentdate, providerid, clinicname, patientid, memberid, plan_code,
treatmentcost, totaltreatmentcost, totalcopay, totalinspays, totaldue, totalpaid, totaldiscount_amount,
tpa_paid_procedure, mdp_collected_amt, cash_collected_amt`,
`proclist[{treatment_procedure_id, procedurecode, altshortdescription, procedurefee, ucr,
addi_discount_amount, inspays, copay, status, tooth, quadrant, remarks, totalpaidAmountofproc}]`,
`appointments[{appointmentid, uniqueID, appointment_type ("Consultation"…), apptdatetime, duration, status}]`.
**`treatment_procedure_id` is what the two calls below take as `treatmentprocedureid`.**

**update_authorised_procedure** `{action, treatmentid, treatmentprocedureid, inspays, remarks_byinsurer, providerid}`
→ `{"result":"success","message":"updating treatment procedure successfully","treatmentid","treatmentprocid"}`.
Fails (`"result":"fail"`): "treatmentprocedureid is wrong.", "treatmentid is wrong.", "providerid is wrong.".

**canceltreatmentprocedure_tpa** `{action, treatmentid, treatmentprocedureid}` → `"result":"success"`.
Fails: "treatmentprocedureid is wrong.", "treatmentid is wrong.".

**tpa_upload_prescription** `{action, appointmentid, imageurl | imagedata (Base64), treatmentid?}` —
jpg/jpeg/png/pdf; without `treatmentid` MDP finds or creates the treatment from the appointment →
`{"result":"success","treatmentid","mediaid",…}`.

## Webhooks (POST to the URL we email to MDP)
`event` = area, `type` = what happened.

| event | types | payload | TPA follow-up |
|---|---|---|---|
| `appointment` | `new, confirmed, cancelled, rescheduled, clinic_update, rescheduled_clinic_update, confirmed_clinic_update, patient_shown, patient_noshow` | `{event, type, appointmentid}` only | `appointment_details(appointmentid)` |
| `treatment` | `new, new_procedure_added, sent_for_auth, authorized, procedure_authorized, procedure_completed, procedure_cancelled, completed, cancelled` | `{event, type, appointmentid, t_detail:{tplanid, patientid, patient_name, patcell, t_startDate, clinicname, doctorname, status, proclist:[{t_proc_id, procedurecode, altshortdescription, procedurefee, ucr, addi_discount_amount, inspays, copay, status, tooth, quadrant, remarks, totalpaidAmountofproc}]}, procedureid?}` | `gettreatmentfortpa` |
| `prescription` | `new_prescription_uploaded` | `{event, type, appointmentid, treatmentid, patientid, patient_name, doctorname, clinicname, prescription_url}` | — |
| `invoice` | `new_invoice_uploaded` | `{event, type, treatmentid, patientid, invoice_number, invoice_url, appointmentid}` | — |

- `t_detail.tplanid` is the unique treatment value. `procedureid` is optional and comes with procedure events.
- **[Onsurity note]** `procedure_pay_self` was in our older notes but is NOT in this guide's type list.
- **[Onsurity note]** The treatment webhook example carries `t_proc_id` but no numeric `treatmentid`;
  `gettreatmentfortpa` needs `treatmentid`. Where we get `treatmentid` from on a treatment event is
  not stated in the guide — ask MDP if a webhook arrives without it.
