Load the LetsDoc database seed data — specialties, provider-speciality mappings, and inventory for partner_details_id=6.

## LetsDoc Specialty Seed Data

All 28 specialties for `partner_details_id = 6` (LetsDoc).

### Table: `speciality`

```sql
INSERT INTO speciality (name, is_active, icon, description, partner_details_id, priority) VALUES
('GENERAL PHYSICIAN', 1, 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/General_Physician.png', NULL, 6, NULL),
('DENTISTRY', 1, 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Dentist.png', NULL, 6, NULL),
('DERMATOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Skin_Hair_Specialist_gvgzlm.png', NULL, 6, NULL),
('DIABETES CONSULT', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1596530262/icons/specialties/Diabetes.png', NULL, 6, NULL),
('DIAGNOSTIC CONSULTATION', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619609041/icons/specialties/Pathologist_hoqind.png', NULL, 6, NULL),
('EAR NOSE AND THROAT', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Ear_Nose_Throat_Specialist_enfqlp.png', NULL, 6, NULL),
('ENT', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Ear_Nose_Throat_Specialist_enfqlp.png', NULL, 6, NULL),
('GYNECOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Gynaecologist.png', NULL, 6, NULL),
('HAIR SCALP CARE', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Skin_Hair_Specialist_gvgzlm.png', NULL, 6, NULL),
('INFERTILITY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', NULL, 6, NULL),
('LACTATION CONSULTATION', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', NULL, 6, NULL),
('OPHTHALMOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Eye_Specialist_l7tnbs.png', NULL, 6, NULL),
('ORTHOPEDICS', 1, 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png', NULL, 6, NULL),
('PAIN MANAGEMENT', 1, 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png', NULL, 6, NULL),
('PEDIATRICS', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', NULL, 6, NULL),
('PREGNANCY ISSUES', 1, 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Gynaecologist.png', NULL, 6, NULL),
('PSYCHIATRY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619593634/icons/specialties/Psychiatrist_f5badz.png', NULL, 6, NULL),
('SEXOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530264/icons/specialties/Sexologist.png', NULL, 6, NULL),
('CARDIOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619594464/icons/specialties/Heart_Specialist_xlogbx.png', NULL, 6, NULL),
('ENDOCRINOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', NULL, 6, NULL),
('GASTROENTEROLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619608852/icons/specialties/Gasteroenterologist_hpc1xx.png', NULL, 6, NULL),
('NEPHROLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png', NULL, 6, NULL),
('NEUROLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1596530264/icons/specialties/Psychologist.png', NULL, 6, NULL),
('ONCOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png', NULL, 6, NULL),
('PSYCHOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1596530264/icons/specialties/Psychologist.png', NULL, 6, NULL),
('PULMONOLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', NULL, 6, NULL),
('UROLOGIST', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png', NULL, 6, NULL),
('UROLOGY', 1, 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png', NULL, 6, NULL);
```

---

### Table: `provider_speciality_map`

Maps specialties (IDs 57–84) to provider partner_id=6. IDs 63–90.

```sql
INSERT INTO provider_speciality_map (id, is_active, name, speciality_id, description, icon, partner_id, speciality_map_id) VALUES
(63, 1, 'GENERAL PHYSICIAN', 57, 'GENERAL PHYSICIAN', 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/General_Physician.png', 6, 57),
(64, 1, 'DENTISTRY', 58, 'DENTISTRY', 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Dentist.png', 6, 58),
(65, 1, 'DERMATOLOGY', 59, 'DERMATOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Skin_Hair_Specialist_gvgzlm.png', 6, 59),
(66, 1, 'DIABETES CONSULT', 60, 'DIABETES CONSULT', 'https://res.cloudinary.com/onsurity/image/upload/v1596530262/icons/specialties/Diabetes.png', 6, 60),
(67, 1, 'DIAGNOSTIC CONSULTATION', 61, 'DIAGNOSTIC CONSULTATION', 'https://res.cloudinary.com/onsurity/image/upload/v1619609041/icons/specialties/Pathologist_hoqind.png', 6, 61),
(68, 1, 'EAR NOSE AND THROAT', 62, 'EAR NOSE AND THROAT', 'https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Ear_Nose_Throat_Specialist_enfqlp.png', 6, 62),
(69, 1, 'ENT', 63, 'ENT', 'https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Ear_Nose_Throat_Specialist_enfqlp.png', 6, 63),
(70, 1, 'GYNECOLOGY', 64, 'GYNECOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Gynaecologist.png', 6, 64),
(71, 1, 'HAIR SCALP CARE', 65, 'HAIR SCALP CARE', 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Skin_Hair_Specialist_gvgzlm.png', 6, 65),
(72, 1, 'INFERTILITY', 66, 'INFERTILITY', 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', 6, 66),
(73, 1, 'LACTATION CONSULTATION', 67, 'LACTATION CONSULTATION', 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', 6, 67),
(74, 1, 'OPHTHALMOLOGY', 68, 'OPHTHALMOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1619502559/icons/specialties/Eye_Specialist_l7tnbs.png', 6, 68),
(75, 1, 'ORTHOPEDICS', 69, 'ORTHOPEDICS', 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png', 6, 69),
(76, 1, 'PAIN MANAGEMENT', 70, 'PAIN MANAGEMENT', 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png', 6, 70),
(77, 1, 'PEDIATRICS', 71, 'PEDIATRICS', 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', 6, 71),
(78, 1, 'PREGNANCY ISSUES', 72, 'PREGNANCY ISSUES', 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530262/icons/specialties/Gynaecologist.png', 6, 72),
(79, 1, 'PSYCHIATRY', 73, 'PSYCHIATRY', 'https://res.cloudinary.com/onsurity/image/upload/v1619593634/icons/specialties/Psychiatrist_f5badz.png', 6, 73),
(80, 1, 'SEXOLOGY', 74, 'SEXOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530264/icons/specialties/Sexologist.png', 6, 74),
(81, 1, 'CARDIOLOGY', 75, 'CARDIOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1619594464/icons/specialties/Heart_Specialist_xlogbx.png', 6, 75),
(82, 1, 'ENDOCRINOLOGY', 76, 'ENDOCRINOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', 6, 76),
(83, 1, 'GASTROENTEROLOGY', 77, 'GASTROENTEROLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1619608852/icons/specialties/Gasteroenterologist_hpc1xx.png', 6, 77),
(84, 1, 'NEPHROLOGY', 78, 'NEPHROLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png', 6, 78),
(85, 1, 'NEUROLOGY', 79, 'NEUROLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1596530264/icons/specialties/Psychologist.png', 6, 79),
(86, 1, 'ONCOLOGY', 80, 'ONCOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/q_auto/v1596530263/icons/specialties/Orthopedist.png', 6, 80),
(87, 1, 'PSYCHOLOGY', 81, 'PSYCHOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1596530264/icons/specialties/Psychologist.png', 6, 81),
(88, 1, 'PULMONOLOGY', 82, 'PULMONOLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1619502558/icons/specialties/Childcare_lydc1c.png', 6, 82),
(89, 1, 'UROLOGIST', 83, 'UROLOGIST', 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png', 6, 83),
(90, 1, 'UROLOGY', 84, 'UROLOGY', 'https://res.cloudinary.com/onsurity/image/upload/v1619502560/icons/specialties/Urologist_bvqxww.png', 6, 84);
```

---

### Quick Reference

| Specialty ID | Map ID | Name |
|---|---|---|
| 57 | 63 | GENERAL PHYSICIAN |
| 58 | 64 | DENTISTRY |
| 59 | 65 | DERMATOLOGY |
| 60 | 66 | DIABETES CONSULT |
| 61 | 67 | DIAGNOSTIC CONSULTATION |
| 62 | 68 | EAR NOSE AND THROAT |
| 63 | 69 | ENT |
| 64 | 70 | GYNECOLOGY |
| 65 | 71 | HAIR SCALP CARE |
| 66 | 72 | INFERTILITY |
| 67 | 73 | LACTATION CONSULTATION |
| 68 | 74 | OPHTHALMOLOGY |
| 69 | 75 | ORTHOPEDICS |
| 70 | 76 | PAIN MANAGEMENT |
| 71 | 77 | PEDIATRICS |
| 72 | 78 | PREGNANCY ISSUES |
| 73 | 79 | PSYCHIATRY |
| 74 | 80 | SEXOLOGY |
| 75 | 81 | CARDIOLOGY |
| 76 | 82 | ENDOCRINOLOGY |
| 77 | 83 | GASTROENTEROLOGY |
| 78 | 84 | NEPHROLOGY |
| 79 | 85 | NEUROLOGY |
| 80 | 86 | ONCOLOGY |
| 81 | 87 | PSYCHOLOGY |
| 82 | 88 | PULMONOLOGY |
| 83 | 89 | UROLOGIST |
| 84 | 90 | UROLOGY |

---

### Table: `inventory`

SKUs CBS-6001 to CBS-6028, mapping to speciality IDs 57–84. All use `booking_type_id=1`, `mode_id=1`, `purchase_quantity_limit=1`.

```sql
INSERT INTO inventory (sku_id, speciality_id, booking_type_id, mode_id, purchase_quantity_limit, is_active) VALUES
('CBS-6001', 57, 1, 1, 1, 1),
('CBS-6002', 58, 1, 1, 1, 1),
('CBS-6003', 59, 1, 1, 1, 1),
('CBS-6004', 60, 1, 1, 1, 1),
('CBS-6005', 61, 1, 1, 1, 1),
('CBS-6006', 62, 1, 1, 1, 1),
('CBS-6007', 63, 1, 1, 1, 1),
('CBS-6008', 64, 1, 1, 1, 1),
('CBS-6009', 65, 1, 1, 1, 1),
('CBS-6010', 66, 1, 1, 1, 1),
('CBS-6011', 67, 1, 1, 1, 1),
('CBS-6012', 68, 1, 1, 1, 1),
('CBS-6013', 69, 1, 1, 1, 1),
('CBS-6014', 70, 1, 1, 1, 1),
('CBS-6015', 71, 1, 1, 1, 1),
('CBS-6016', 72, 1, 1, 1, 1),
('CBS-6017', 73, 1, 1, 1, 1),
('CBS-6018', 74, 1, 1, 1, 1),
('CBS-6019', 75, 1, 1, 1, 1),
('CBS-6020', 76, 1, 1, 1, 1),
('CBS-6021', 77, 1, 1, 1, 1),
('CBS-6022', 78, 1, 1, 1, 1),
('CBS-6023', 79, 1, 1, 1, 1),
('CBS-6024', 80, 1, 1, 1, 1),
('CBS-6025', 81, 1, 1, 1, 1),
('CBS-6026', 82, 1, 1, 1, 1),
('CBS-6027', 83, 1, 1, 1, 1),
('CBS-6028', 84, 1, 1, 1, 1);
```

---

### Quick Reference

| SKU | Specialty ID | Map ID | Name |
|---|---|---|---|
| CBS-6001 | 57 | 63 | GENERAL PHYSICIAN |
| CBS-6002 | 58 | 64 | DENTISTRY |
| CBS-6003 | 59 | 65 | DERMATOLOGY |
| CBS-6004 | 60 | 66 | DIABETES CONSULT |
| CBS-6005 | 61 | 67 | DIAGNOSTIC CONSULTATION |
| CBS-6006 | 62 | 68 | EAR NOSE AND THROAT |
| CBS-6007 | 63 | 69 | ENT |
| CBS-6008 | 64 | 70 | GYNECOLOGY |
| CBS-6009 | 65 | 71 | HAIR SCALP CARE |
| CBS-6010 | 66 | 72 | INFERTILITY |
| CBS-6011 | 67 | 73 | LACTATION CONSULTATION |
| CBS-6012 | 68 | 74 | OPHTHALMOLOGY |
| CBS-6013 | 69 | 75 | ORTHOPEDICS |
| CBS-6014 | 70 | 76 | PAIN MANAGEMENT |
| CBS-6015 | 71 | 77 | PEDIATRICS |
| CBS-6016 | 72 | 78 | PREGNANCY ISSUES |
| CBS-6017 | 73 | 79 | PSYCHIATRY |
| CBS-6018 | 74 | 80 | SEXOLOGY |
| CBS-6019 | 75 | 81 | CARDIOLOGY |
| CBS-6020 | 76 | 82 | ENDOCRINOLOGY |
| CBS-6021 | 77 | 83 | GASTROENTEROLOGY |
| CBS-6022 | 78 | 84 | NEPHROLOGY |
| CBS-6023 | 79 | 85 | NEUROLOGY |
| CBS-6024 | 80 | 86 | ONCOLOGY |
| CBS-6025 | 81 | 87 | PSYCHOLOGY |
| CBS-6026 | 82 | 88 | PULMONOLOGY |
| CBS-6027 | 83 | 89 | UROLOGIST |
| CBS-6028 | 84 | 90 | UROLOGY |

**Partner ID:** 6 (LetsDoc) | **Speciality IDs:** 57–84 | **Map IDs:** 63–90 | **SKUs:** CBS-6001–CBS-6028
