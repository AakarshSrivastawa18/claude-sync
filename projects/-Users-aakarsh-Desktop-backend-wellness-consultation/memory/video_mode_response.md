---
name: Video Mode Booking Options Response
description: Expected Video mode response data from the booking options V2 API with all 28 LetsDoc specialities
type: reference
---

Video mode booking options response data for the V2 API (`/api/v2/booking/{userId}/onBeHalfOf/{memberId}/options`):

```json
{
    "value": "Video",
    "icon": "https://static-assets.onsurity.com/doctor_consultation_icon/phone.svg",
    "comingSoon": false,
    "modeIdentity": "VIDEO",
    "bookingType": [
        {
            "title": "Right Now",
            "subTitle": "Doctor will call within 15 mins",
            "price": null,
            "specialities": [
                {"name": "GENERAL PHYSICIAN", "icon": "https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/General_Physician.png", "skuId": "CBS-6001", "priority": null},
                {"name": "DENTISTRY", "icon": "https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Dentist.png", "skuId": "CBS-6002", "priority": null},
                {"name": "DERMATOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Skin_Hair_Specialist_gvgzlm.png", "skuId": "CBS-6003", "priority": null},
                {"name": "DIABETES CONSULT", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1596530262/icons/specialties/Diabetes.png", "skuId": "CBS-6004", "priority": null},
                {"name": "DIAGNOSTIC CONSULTATION", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619609041/icons/specialties/Pathologist_hoqind.png", "skuId": "CBS-6005", "priority": null},
                {"name": "EAR NOSE AND THROAT", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Ear_Nose_Throat_Specialist_enfqlp.png", "skuId": "CBS-6006", "priority": null},
                {"name": "ENT", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Ear_Nose_Throat_Specialist_enfqlp.png", "skuId": "CBS-6007", "priority": null},
                {"name": "GYNECOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Gynaecologist.png", "skuId": "CBS-6008", "priority": null},
                {"name": "HAIR SCALP CARE", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Skin_Hair_Specialist_gvgzlm.png", "skuId": "CBS-6009", "priority": null},
                {"name": "INFERTILITY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png", "skuId": "CBS-6010", "priority": null},
                {"name": "LACTATION CONSULTATION", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png", "skuId": "CBS-6011", "priority": null},
                {"name": "OPHTHALMOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Eye_Specialist_l7tnbs.png", "skuId": "CBS-6012", "priority": null},
                {"name": "ORTHOPEDICS", "icon": "https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png", "skuId": "CBS-6013", "priority": null},
                {"name": "PAIN MANAGEMENT", "icon": "https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png", "skuId": "CBS-6014", "priority": null},
                {"name": "PEDIATRICS", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png", "skuId": "CBS-6015", "priority": null},
                {"name": "PREGNANCY ISSUES", "icon": "https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Gynaecologist.png", "skuId": "CBS-6016", "priority": null},
                {"name": "PSYCHIATRY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619593634/icons/specialties/Psychiatrist_f5badz.png", "skuId": "CBS-6017", "priority": null},
                {"name": "SEXOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530264/icons/specialties/Sexologist.png", "skuId": "CBS-6018", "priority": null},
                {"name": "CARDIOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619594464/icons/specialties/Heart_Specialist_xlogbx.png", "skuId": "CBS-6019", "priority": null},
                {"name": "ENDOCRINOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png", "skuId": "CBS-6020", "priority": null},
                {"name": "GASTROENTEROLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619608852/icons/specialties/Gasteroenterologist_hpc1xx.png", "skuId": "CBS-6021", "priority": null},
                {"name": "NEPHROLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png", "skuId": "CBS-6022", "priority": null},
                {"name": "NEUROLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1596530264/icons/specialties/Psychologist.png", "skuId": "CBS-6023", "priority": null},
                {"name": "ONCOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png", "skuId": "CBS-6024", "priority": null},
                {"name": "PSYCHOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1596530264/icons/specialties/Psychologist.png", "skuId": "CBS-6025", "priority": null},
                {"name": "PULMONOLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png", "skuId": "CBS-6026", "priority": null},
                {"name": "UROLOGIST", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png", "skuId": "CBS-6027", "priority": null},
                {"name": "UROLOGY", "icon": "https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png", "skuId": "CBS-6028", "priority": null}
            ],
            "isFree": true,
            "isComingSoon": false
        }
    ]
}
```

DB details:
- Speciality table: ids 57-84, partner_details_id = 6
- Provider speciality map: ids 63-90, partner_id = 6
- Inventory: ids 264-291, sku CBS-6001 to CBS-6028, booking_type_id = 1, mode_id = 1
