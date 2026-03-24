# =============================================================================
# FILE: chatbot.py
# PURPOSE: Self-contained medical chatbot — NO API KEY NEEDED
#          Uses a built-in knowledge base about all 5 lung diseases.
#          Works 100% offline, no internet required after install.
# =============================================================================

import re
from flask import Blueprint, request, jsonify, render_template_string

chatbot_bp = Blueprint('chatbot', __name__)

# =============================================================================
# KNOWLEDGE BASE — all disease info stored here
# =============================================================================

KNOWLEDGE = {
    'Bacterial_Pneumonia': {
        'name': 'Bacterial Pneumonia',
        'what': (
            'Bacterial Pneumonia is a lung infection caused by bacteria, most commonly '
            'Streptococcus pneumoniae (also called pneumococcus). The bacteria infect '
            'the air sacs (alveoli) in your lungs, causing them to fill with fluid and pus. '
            'This makes it hard to breathe properly and get enough oxygen.'
        ),
        'causes': (
            'It is caused by bacteria entering your lungs. Common causes include: '
            'breathing in bacteria from the air, getting sick after a cold or flu that '
            'weakens your immune system, smoking, being elderly or very young, or having '
            'a weakened immune system due to diabetes or other conditions.'
        ),
        'symptoms': [
            'High fever (38.5°C or above) with chills and shaking',
            'Cough with thick yellow, green, or brown mucus/phlegm',
            'Sharp chest pain that gets worse when you breathe or cough',
            'Fast or difficult breathing (shortness of breath)',
            'Fatigue and weakness — feeling very tired',
            'Loss of appetite (not feeling hungry)',
            'Sweating heavily',
            'Lips or fingernails turning bluish (low oxygen — emergency sign)',
        ],
        'treatment': (
            'Bacterial Pneumonia is treated with antibiotics prescribed by a doctor. '
            'Common antibiotics include Amoxicillin or Azithromycin. You also need '
            'plenty of rest, lots of fluids (water, soups), and medicines to reduce '
            'fever. Most people recover in 1-3 weeks. Severe cases may need hospitalisation '
            'with IV antibiotics and oxygen therapy.'
        ),
        'emergency': [
            'Lips or fingernails turning blue',
            'Breathing very fast (more than 30 breaths per minute)',
            'Confusion or difficulty staying awake',
            'Chest pain that is severe',
            'Oxygen saturation below 90%',
        ],
        'prevention': [
            'Get the pneumococcal vaccine (available free at government hospitals)',
            'Get the annual flu vaccine',
            'Wash hands regularly',
            'Avoid smoking',
            'Eat healthy food to keep immune system strong',
        ],
        'contagious': (
            'Yes, bacterial pneumonia can spread through coughing and sneezing. '
            'Cover your mouth when coughing, wash hands often, and avoid close contact '
            'with others until your doctor says you are no longer contagious (usually '
            'after 24-48 hours of antibiotics).'
        ),
        'recovery': (
            'With proper antibiotic treatment, most people start feeling better in 3-5 days. '
            'Full recovery usually takes 1-3 weeks. Elderly people or those with other '
            'health conditions may take longer. Always finish the full course of antibiotics '
            'even if you feel better, to prevent the bacteria from coming back.'
        ),
        'urgency': 'HIGH',
    },

    'Viral_Pneumonia': {
        'name': 'Viral Pneumonia',
        'what': (
            'Viral Pneumonia is a lung infection caused by viruses such as Influenza (flu), '
            'RSV (Respiratory Syncytial Virus), or Adenovirus. Unlike bacterial pneumonia, '
            'it cannot be treated with antibiotics. It usually starts milder but can become '
            'serious, especially in children, elderly people, and those with weak immunity.'
        ),
        'causes': (
            'It is caused by viruses that spread through the air when an infected person '
            'coughs or sneezes. Common viruses include: Influenza A and B (flu virus), '
            'RSV, Rhinovirus (common cold), and Adenovirus. It often develops after a '
            'cold or flu that moves down into the lungs.'
        ),
        'symptoms': [
            'Gradual onset of fever (usually lower than bacterial pneumonia)',
            'Dry cough (little or no phlegm) — may become productive later',
            'Headache and body/muscle aches',
            'Fatigue and weakness',
            'Shortness of breath',
            'Runny nose and sore throat (in early stages)',
            'Both lungs affected (bilateral) — seen on X-ray',
        ],
        'treatment': (
            'Viral Pneumonia does NOT respond to antibiotics (antibiotics only kill bacteria). '
            'Treatment focuses on: rest, drinking plenty of fluids, medicines to reduce fever '
            '(Paracetamol/Dolo 650), and breathing support if needed. In some cases, antiviral '
            'medicines like Oseltamivir (Tamiflu) may be prescribed if caught early. '
            'Severe cases may need hospitalisation and oxygen therapy.'
        ),
        'emergency': [
            'Breathing very fast or difficulty breathing',
            'Oxygen saturation below 90%',
            'Lips or fingernails turning blue',
            'High fever that does not come down with medicine',
            'Confusion or extreme drowsiness',
        ],
        'prevention': [
            'Get the annual influenza (flu) vaccine',
            'Wash hands frequently with soap for 20 seconds',
            'Avoid touching your face with unwashed hands',
            'Wear a mask in crowded places during flu season',
            'Avoid close contact with sick people',
        ],
        'contagious': (
            'Yes, viral pneumonia is contagious. The virus spreads through respiratory '
            'droplets when an infected person coughs or sneezes. Stay away from others, '
            'wear a mask, and wash hands frequently. You are usually contagious for '
            '5-7 days after symptoms start.'
        ),
        'recovery': (
            'Mild viral pneumonia usually improves in 1-3 weeks with rest and fluids. '
            'However, you may feel tired and weak for several weeks after. '
            'Elderly people, children under 5, and immunocompromised individuals '
            'may take longer and should be monitored carefully by a doctor.'
        ),
        'urgency': 'MODERATE',
    },

    'Corona_Virus_Disease': {
        'name': 'COVID-19 (Corona Virus Disease)',
        'what': (
            'COVID-19 is a respiratory illness caused by the SARS-CoV-2 virus. '
            'On a chest X-ray, it typically shows bilateral ground-glass opacities '
            '(hazy patches in both lungs, often in the outer/lower areas). '
            'Severity ranges from very mild (no symptoms) to critical (severe breathing '
            'failure requiring ICU). It primarily affects the lungs but can also '
            'affect the heart, kidneys, and brain.'
        ),
        'causes': (
            'COVID-19 is caused by the SARS-CoV-2 coronavirus. It spreads through: '
            'respiratory droplets when an infected person coughs, sneezes, or speaks, '
            'touching contaminated surfaces and then touching your face, and in poorly '
            'ventilated indoor spaces (airborne transmission).'
        ),
        'symptoms': [
            'Fever, chills, and sweating',
            'Dry cough (most common symptom)',
            'Shortness of breath or difficulty breathing',
            'Loss of taste (cannot taste food) or smell (anosmia)',
            'Fatigue and body aches',
            'Sore throat and runny nose',
            'Headache',
            'Nausea, vomiting, or diarrhea (in some cases)',
            'Oxygen saturation may drop suddenly — check with pulse oximeter',
        ],
        'treatment': (
            'Mild COVID-19: Home isolation, rest, fluids, Paracetamol for fever. '
            'Monitor oxygen saturation with a pulse oximeter (buy at any medical shop). '
            'Moderate/Severe: Hospital admission, oxygen therapy, Remdesivir or '
            'Dexamethasone as prescribed by doctor. '
            'Keep SpO2 (oxygen level) above 94% at all times. '
            'If SpO2 drops below 90%, go to emergency immediately.'
        ),
        'emergency': [
            'SpO2 (oxygen saturation) below 90% — EMERGENCY',
            'Breathing rate more than 30 per minute',
            'Persistent chest pain or pressure',
            'Confusion, cannot be woken up easily',
            'Lips or fingertips turning blue',
            'Cannot speak full sentences due to breathlessness',
        ],
        'prevention': [
            'Get vaccinated (Covishield, Covaxin, or available vaccine)',
            'Wear N95 or surgical mask in crowded places',
            'Wash hands for 20 seconds with soap frequently',
            'Maintain 6 feet distance from others',
            'Keep rooms well-ventilated and open windows',
            'Avoid crowded, poorly ventilated indoor spaces',
        ],
        'contagious': (
            'Yes, COVID-19 is highly contagious. Isolate yourself immediately in a '
            'separate room at home. Wear a mask even at home. Use separate bathroom '
            'if possible. Inform close contacts to get tested. '
            'Isolation period: minimum 5-7 days from symptom onset, or until '
            'you test negative and are fever-free for 24 hours.'
        ),
        'recovery': (
            'Most mild cases recover in 1-2 weeks. However, some people experience '
            '"Long COVID" — symptoms like fatigue, brain fog, and shortness of breath '
            'that last for weeks or months after recovery. Monitor oxygen levels daily '
            'during recovery. Follow up with your doctor after recovering.'
        ),
        'urgency': 'HIGH',
    },

    'Tuberculosis': {
        'name': 'Tuberculosis (TB)',
        'what': (
            'Tuberculosis (TB) is a serious bacterial infection caused by '
            'Mycobacterium tuberculosis. It primarily attacks the lungs (pulmonary TB) '
            'but can spread to other organs. On a chest X-ray, it typically shows '
            'infiltrates or cavities in the upper lobes of the lungs. '
            'TB is one of the leading infectious disease killers worldwide, '
            'but it is CURABLE with proper treatment.'
        ),
        'causes': (
            'TB is caused by Mycobacterium tuberculosis bacteria that spread through '
            'the air when an infected person coughs, sneezes, speaks, or sings. '
            'You need prolonged close contact to get infected — brief encounters are '
            'usually not enough. Risk factors include: living with a TB patient, '
            'malnutrition, HIV infection, diabetes, crowded living conditions, '
            'and weakened immunity.'
        ),
        'symptoms': [
            'Persistent cough lasting MORE than 3 weeks (most important sign)',
            'Coughing up blood or blood-stained mucus (haemoptysis)',
            'Night sweats — soaking the bed sheets at night',
            'Low-grade fever (slight fever, especially in evenings)',
            'Significant unintentional weight loss',
            'Loss of appetite',
            'Fatigue and weakness',
            'Chest pain while breathing or coughing',
        ],
        'treatment': (
            'TB is treated with a combination of antibiotics for 6-9 months. '
            'The standard DOTS (Directly Observed Treatment Short-course) program: '
            'First 2 months: Isoniazid + Rifampicin + Pyrazinamide + Ethambutol (4 drugs). '
            'Next 4 months: Isoniazid + Rifampicin (2 drugs). '
            'IMPORTANT: Never skip doses and always complete the full course, '
            'even if you feel better. Stopping early leads to drug-resistant TB. '
            'Treatment is FREE at all government hospitals and DOTS centres in India.'
        ),
        'emergency': [
            'Coughing up large amounts of blood — EMERGENCY',
            'Severe difficulty breathing',
            'High fever with confusion',
            'Signs of TB spreading to brain (severe headache, neck stiffness)',
        ],
        'prevention': [
            'BCG vaccination at birth protects children',
            'Complete your full TB treatment course to prevent drug-resistant TB',
            'Isolate until declared non-contagious by doctor (usually 2-3 weeks of treatment)',
            'Cover mouth when coughing, use tissues, dispose safely',
            'Ventilate your home — open windows for fresh air',
            'All household contacts should get tested at a government hospital',
            'Eat nutritious food to strengthen your immune system',
        ],
        'contagious': (
            'YES — active pulmonary TB is contagious. It spreads through the air when '
            'you cough, sneeze, or speak. Isolate immediately, sleep in a separate room, '
            'wear a mask, and open windows for ventilation. '
            'GOOD NEWS: After 2-3 weeks of proper treatment, you usually become '
            'non-contagious. All close contacts (family, coworkers) must be tested. '
            'In India, TB must be reported to the government (it is a notifiable disease).'
        ),
        'recovery': (
            'With proper DOTS treatment, TB is CURABLE in 6-9 months. '
            'You will start feeling better after 2-4 weeks of treatment. '
            'Do NOT stop treatment when you feel better — incomplete treatment '
            'causes Drug-Resistant TB (MDR-TB) which is much harder to treat. '
            'Free treatment is available at all government hospitals and DOTS centres. '
            'Follow up with sputum tests at 2, 5, and 6 months to confirm cure.'
        ),
        'urgency': 'CRITICAL',
    },

    'Normal': {
        'name': 'Normal — No Disease Detected',
        'what': (
            'Great news! Your chest X-ray appears normal. The AI model found no signs '
            'of pneumonia, COVID-19, tuberculosis, or other significant lung disease. '
            'Your lung fields appear clear, with no abnormal opacities, consolidations, '
            'or infiltrates detected.'
        ),
        'causes': 'No disease detected. Your lungs appear healthy.',
        'symptoms': [
            'No pathological findings detected in your X-ray',
            'Clear lung fields on both sides',
            'Normal heart size and shape',
            'No fluid in the lungs',
            'No signs of infection or inflammation',
        ],
        'treatment': (
            'No treatment needed based on this X-ray result. '
            'However, if you have symptoms like persistent cough, fever, or difficulty '
            'breathing, please consult a doctor — the AI may not catch everything, '
            'and a doctor should always confirm results.'
        ),
        'emergency': [
            'See a doctor if you develop fever above 38.5°C',
            'See a doctor if you have a cough lasting more than 3 weeks',
            'See a doctor if you have difficulty breathing',
            'See a doctor if you cough up blood',
        ],
        'prevention': [
            'Continue annual health check-ups',
            'Get flu vaccine every year',
            'Avoid smoking and second-hand smoke',
            'Exercise regularly to keep lungs healthy',
            'Eat fruits and vegetables rich in Vitamin C',
            'Stay up to date with vaccinations',
        ],
        'contagious': 'No disease detected, so there is nothing contagious to worry about.',
        'recovery': (
            'Your lungs appear healthy! Keep up your healthy lifestyle. '
            'If you had symptoms that prompted this X-ray, follow up with your '
            'doctor to discuss the results and whether any further tests are needed.'
        ),
        'urgency': 'NONE',
    },
}

# =============================================================================
# CHATBOT RESPONSE ENGINE
# Matches user input to relevant knowledge and builds a response
# =============================================================================

def get_response(user_message, diagnosis=None):
    """
    Generate a response based on user message and optional diagnosis context.
    No API needed — pure Python logic + knowledge base.
    """
    msg = user_message.lower().strip()

    # Get disease info based on current diagnosis
    disease = KNOWLEDGE.get(diagnosis) if diagnosis else None

    # ── Greeting ──
    if any(w in msg for w in ['hello', 'hi', 'hey', 'namaste', 'vanakkam', 'good morning', 'good evening']):
        if disease:
            return (
                f"Hello! I'm MedBot, your lung health assistant. I can see your X-ray was diagnosed as "
                f"**{disease['name']}**. I'm here to answer all your questions about this condition. "
                f"What would you like to know? You can ask about symptoms, treatment, whether it's contagious, "
                f"recovery time, or when to go to the hospital."
            )
        return (
            "Hello! I'm MedBot, your lung health assistant. I can answer questions about "
            "Bacterial Pneumonia, Viral Pneumonia, COVID-19, Tuberculosis, and lung health in general. "
            "What would you like to know?"
        )

    # ── What is / explain / meaning ──
    if any(w in msg for w in ['what is', 'what does', 'explain', 'meaning', 'tell me about', 'describe',
                               'diagnosis mean', 'what does my', 'understand']):
        # Check if asking about a specific disease
        for key, info in KNOWLEDGE.items():
            if any(n.lower() in msg for n in [key.lower(), info['name'].lower(),
                                               key.replace('_',' ').lower()]):
                return (
                    f"**{info['name']}**\n\n"
                    f"{info['what']}\n\n"
                    f"Urgency level: {info['urgency']}. "
                    f"{'Please see a doctor promptly.' if info['urgency'] != 'NONE' else 'No immediate action needed, but stay healthy!'}"
                )
        if disease:
            return (
                f"**{disease['name']}**\n\n"
                f"{disease['what']}\n\n"
                f"Would you like to know about the symptoms, treatment, or whether it is contagious?"
            )
        return (
            "I can explain any of the 5 conditions I know about:\n"
            "- Bacterial Pneumonia\n- Viral Pneumonia\n- COVID-19\n"
            "- Tuberculosis (TB)\n- Normal (healthy lungs)\n\n"
            "Which condition would you like me to explain?"
        )

    # ── Symptoms ──
    if any(w in msg for w in ['symptom', 'signs', 'sign of', 'feel', 'feeling', 'watch for',
                               'look out', 'notice', 'experience']):
        target = disease
        for key, info in KNOWLEDGE.items():
            if any(n.lower() in msg for n in [key.lower(), info['name'].lower(),
                                               key.replace('_',' ').lower()]):
                target = info
                break
        if target:
            syms = '\n'.join([f"- {s}" for s in target['symptoms']])
            return (
                f"**Symptoms of {target['name']}:**\n\n{syms}\n\n"
                f"If you experience difficulty breathing, lips turning blue, "
                f"or oxygen levels dropping, go to the emergency room immediately."
            )
        return (
            "Please tell me which condition you want symptoms for:\n"
            "Bacterial Pneumonia, Viral Pneumonia, COVID-19, or Tuberculosis?"
        )

    # ── Treatment / medicine / cure ──
    if any(w in msg for w in ['treatment', 'treat', 'medicine', 'medication', 'cure', 'drug',
                               'antibiotic', 'tablet', 'doctor give', 'given', 'hospital do',
                               'how to treat', 'remedy', 'heal']):
        target = disease
        for key, info in KNOWLEDGE.items():
            if any(n.lower() in msg for n in [key.lower(), info['name'].lower(),
                                               key.replace('_',' ').lower()]):
                target = info
                break
        if target:
            return (
                f"**Treatment for {target['name']}:**\n\n"
                f"{target['treatment']}\n\n"
                f"Important: Always follow your doctor's prescription. "
                f"Never self-medicate without consulting a qualified physician."
            )
        return "Which condition's treatment would you like to know about?"

    # ── Contagious / spread / infect ──
    if any(w in msg for w in ['contagious', 'spread', 'infect', 'catch', 'transmit',
                               'family', 'safe around', 'others', 'contact', 'isolat']):
        target = disease
        for key, info in KNOWLEDGE.items():
            if any(n.lower() in msg for n in [key.lower(), info['name'].lower(),
                                               key.replace('_',' ').lower()]):
                target = info
                break
        if target:
            return (
                f"**Is {target['name']} contagious?**\n\n"
                f"{target['contagious']}"
            )
        return "Which condition would you like to know about regarding contagiousness?"

    # ── Recovery / how long / duration ──
    if any(w in msg for w in ['recover', 'recovery', 'how long', 'duration', 'days', 'weeks',
                               'months', 'time', 'get better', 'heal', 'improve']):
        target = disease
        for key, info in KNOWLEDGE.items():
            if any(n.lower() in msg for n in [key.lower(), info['name'].lower(),
                                               key.replace('_',' ').lower()]):
                target = info
                break
        if target:
            return (
                f"**Recovery from {target['name']}:**\n\n"
                f"{target['recovery']}"
            )
        return "Which condition's recovery time would you like to know about?"

    # ── Emergency / hospital / ER / danger ──
    if any(w in msg for w in ['emergency', 'hospital', 'er ', 'icu', 'danger', 'serious',
                               'urgent', 'go to', 'when should', 'critical', 'oxygen',
                               'breathing', 'breathe', 'spo2']):
        target = disease
        for key, info in KNOWLEDGE.items():
            if any(n.lower() in msg for n in [key.lower(), info['name'].lower(),
                                               key.replace('_',' ').lower()]):
                target = info
                break
        if target:
            signs = '\n'.join([f"- {s}" for s in target['emergency']])
            return (
                f"**Go to the Emergency Room immediately if you have:**\n\n{signs}\n\n"
                f"Do not wait — these are warning signs that need urgent medical attention. "
                f"Call 108 (India emergency) or go to the nearest hospital."
            )
        return (
            "**General emergency signs for any lung condition:**\n\n"
            "- Oxygen saturation (SpO2) below 90%\n"
            "- Lips or fingernails turning blue\n"
            "- Breathing rate more than 30 per minute\n"
            "- Cannot complete a sentence without stopping to breathe\n"
            "- Confusion or cannot be woken up\n\n"
            "Call 108 or go to the nearest hospital immediately."
        )

    # ── Prevention / prevent / avoid ──
    if any(w in msg for w in ['prevent', 'prevention', 'avoid', 'protect', 'vaccine',
                               'vaccination', 'safe', 'precaution']):
        target = disease
        for key, info in KNOWLEDGE.items():
            if any(n.lower() in msg for n in [key.lower(), info['name'].lower(),
                                               key.replace('_',' ').lower()]):
                target = info
                break
        if target:
            prev = '\n'.join([f"- {p}" for p in target['prevention']])
            return (
                f"**Prevention tips for {target['name']}:**\n\n{prev}"
            )
        return "Which condition's prevention tips would you like?"

    # ── Causes / reason / why ──
    if any(w in msg for w in ['cause', 'causes', 'reason', 'why', 'how did', 'how do i get',
                               'what causes', 'origin']):
        target = disease
        for key, info in KNOWLEDGE.items():
            if any(n.lower() in msg for n in [key.lower(), info['name'].lower(),
                                               key.replace('_',' ').lower()]):
                target = info
                break
        if target:
            return (
                f"**Causes of {target['name']}:**\n\n{target['causes']}"
            )
        return "Which condition's causes would you like to know about?"

    # ── Confidence score / percentage / accuracy ──
    if any(w in msg for w in ['confidence', 'percent', '%', 'accuracy', 'sure', 'certain',
                               'reliable', 'trust', 'score mean']):
        return (
            "**What does the confidence score mean?**\n\n"
            "The confidence score (e.g. 94.2%) shows how certain the V-Net AI model is "
            "about its diagnosis.\n\n"
            "- **Above 85%** — High confidence. The model is very sure about this result.\n"
            "- **70% to 85%** — Moderate confidence. Result is likely correct but confirm with a doctor.\n"
            "- **Below 70%** — Low confidence. Please consult a doctor for proper diagnosis.\n\n"
            "Remember: This is an AI tool to assist, not replace, a doctor. "
            "Always get your result confirmed by a qualified radiologist or physician."
        )

    # ── Diet / food / eat / nutrition ──
    if any(w in msg for w in ['food', 'diet', 'eat', 'nutrition', 'drink', 'avoid eating',
                               'what to eat']):
        return (
            "**Foods that help lung recovery:**\n\n"
            "- Turmeric milk (haldi doodh) — anti-inflammatory\n"
            "- Ginger tea with honey — soothes throat and airways\n"
            "- Citrus fruits (orange, lemon) — Vitamin C boosts immunity\n"
            "- Garlic — natural antimicrobial properties\n"
            "- Warm soups and broths — keep you hydrated\n"
            "- Green leafy vegetables (spinach, methi) — iron and nutrients\n\n"
            "**Avoid:**\n"
            "- Fried and oily foods (worsen inflammation)\n"
            "- Cold drinks and ice cream\n"
            "- Dairy products if they increase your mucus\n"
            "- Smoking and alcohol — very harmful for lungs\n\n"
            "Drink at least 8-10 glasses of warm water per day."
        )

    # ── Exercise / activity / rest ──
    if any(w in msg for w in ['exercise', 'walk', 'gym', 'activity', 'rest', 'sleep',
                               'sport', 'work', 'physical']):
        if disease and disease['urgency'] in ['HIGH', 'CRITICAL']:
            return (
                f"During active {disease['name']}, you should rest as much as possible. "
                f"Do not do strenuous exercise while sick. Once you start recovering and "
                f"your doctor gives clearance, you can start with light walking. "
                f"Gradually increase activity over 4-6 weeks. Listen to your body — "
                f"if you feel breathless or dizzy, stop and rest immediately."
            )
        return (
            "During lung illness:\n"
            "- Rest is the most important thing in the first 1-2 weeks\n"
            "- Light walking inside the house is okay if you feel up to it\n"
            "- Avoid strenuous exercise until fully recovered\n"
            "- Deep breathing exercises (pranayama) help lung recovery\n"
            "- Gradually return to normal activity as you improve\n\n"
            "Always get your doctor's approval before resuming exercise after a serious lung infection."
        )

    # ── Test / doctor / what will doctor do ──
    if any(w in msg for w in ['test', 'doctor', 'what will', 'check', 'diagnose',
                               'blood test', 'sputum', 'scan', 'examination']):
        target = disease
        if target and target == KNOWLEDGE.get('Tuberculosis'):
            return (
                "**Tests your doctor will likely do for Tuberculosis:**\n\n"
                "- Sputum smear microscopy (check phlegm under microscope)\n"
                "- CBNAAT/GeneXpert test (fast TB detection + drug resistance check)\n"
                "- Chest X-ray (confirm lung involvement)\n"
                "- Tuberculin skin test (Mantoux test)\n"
                "- Blood tests (CBC, ESR, HIV test)\n\n"
                "All these tests are FREE at government hospitals and DOTS centres in India."
            )
        return (
            "**Tests your doctor may order:**\n\n"
            "- Chest X-ray — to confirm and see extent of lung infection\n"
            "- Blood tests (CBC) — to check for infection markers\n"
            "- Sputum culture — to identify specific bacteria\n"
            "- Pulse oximetry — to measure oxygen levels\n"
            "- PCR/RTPCR test — for COVID-19 confirmation\n"
            "- CT scan of chest — for detailed view if needed\n\n"
            "Your doctor will decide which tests are needed based on your symptoms."
        )

    # ── Thanks / thank you ──
    if any(w in msg for w in ['thank', 'thanks', 'helpful', 'good', 'great', 'nice',
                               'appreciate', 'nandri']):
        return (
            "You're welcome! I'm glad I could help. "
            "Please remember to consult a qualified doctor to confirm your diagnosis and get proper treatment. "
            "Take care of yourself and get well soon! 🙏"
        )

    # ── Specific disease queries by name ──
    for key, info in KNOWLEDGE.items():
        if (key.lower() in msg or
            info['name'].lower() in msg or
            key.replace('_', ' ').lower() in msg):
            return (
                f"**{info['name']}**\n\n"
                f"{info['what']}\n\n"
                f"What would you like to know specifically? I can tell you about:\n"
                f"- Symptoms\n- Treatment\n- Whether it's contagious\n"
                f"- Recovery time\n- When to go to hospital\n- Prevention"
            )

    # ── Default — use diagnosis context or ask for clarification ──
    if disease:
        return (
            f"I'm here to help you understand your diagnosis of **{disease['name']}**. "
            f"Here's what I can tell you about:\n\n"
            f"- What is {disease['name']}?\n"
            f"- Symptoms to watch for\n"
            f"- Treatment options\n"
            f"- Is it contagious?\n"
            f"- How long to recover?\n"
            f"- When to go to the emergency room?\n"
            f"- Prevention tips\n\n"
            f"Just ask me any of these questions!"
        )

    return (
        "I can help you with information about lung diseases. Try asking me:\n\n"
        "- 'What is Bacterial Pneumonia?'\n"
        "- 'Is COVID-19 contagious?'\n"
        "- 'What are the symptoms of Tuberculosis?'\n"
        "- 'How long does recovery take?'\n"
        "- 'When should I go to the hospital?'\n"
        "- 'What food should I eat?'\n\n"
        "What would you like to know?"
    )


# =============================================================================
# CHATBOT PAGE HTML
# =============================================================================

CHATBOT_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MedBot — Lung Health Assistant</title>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,500&display=swap" rel="stylesheet">
<style>
:root{
  --bg:#0a0f1a;--surface:#111827;--surface2:#1a2234;
  --border:#1e2d45;--border2:#243352;
  --accent:#3b82f6;--accent2:#60a5fa;
  --text:#e2e8f0;--muted:#64748b;--muted2:#94a3b8;
  --green:#10b981;--red:#ef4444;--radius:16px;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;overflow:hidden}
body{background:var(--bg);color:var(--text);font-family:'DM Sans',sans-serif;
     font-size:15px;display:flex;flex-direction:column;height:100vh}
body::before{content:'';position:fixed;inset:0;pointer-events:none;z-index:0;
  background:radial-gradient(ellipse 60% 50% at 20% 10%,rgba(59,130,246,.08) 0%,transparent 70%),
             radial-gradient(ellipse 40% 40% at 80% 80%,rgba(13,148,136,.07) 0%,transparent 70%)}
.topbar{display:flex;align-items:center;justify-content:space-between;
        padding:14px 24px;background:rgba(17,24,39,.95);
        border-bottom:1px solid var(--border);position:relative;z-index:10;flex-shrink:0}
.brand{display:flex;align-items:center;gap:12px}
.brand-icon{width:36px;height:36px;background:linear-gradient(135deg,#3b82f6,#0d9488);
            border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:18px}
.brand-name{font-family:'Instrument Serif',serif;font-size:20px;letter-spacing:-.3px}
.brand-sub{font-size:11px;color:var(--muted);font-weight:300}
.status-row{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--muted2)}
.dot-live{width:7px;height:7px;border-radius:50%;background:var(--green);
          box-shadow:0 0 6px var(--green);animation:pdot 2s infinite}
@keyframes pdot{0%,100%{opacity:1}50%{opacity:.4}}
.back-link{font-size:12px;color:var(--accent2);text-decoration:none;
           padding:6px 12px;border:1px solid var(--border2);border-radius:8px;transition:background .2s}
.back-link:hover{background:var(--surface2)}
#diag-banner{display:none;margin:10px 16px 0;padding:10px 16px;
             background:var(--surface2);border:1px solid var(--border2);
             border-left:3px solid var(--accent);border-radius:10px;
             font-size:13px;color:var(--muted2);flex-shrink:0;position:relative;z-index:5}
#diag-banner span{color:var(--text);font-weight:500}
.main{flex:1;display:flex;flex-direction:column;overflow:hidden;position:relative;z-index:1}
#messages{flex:1;overflow-y:auto;padding:20px 16px 8px;display:flex;
          flex-direction:column;gap:14px;scroll-behavior:smooth}
#messages::-webkit-scrollbar{width:4px}
#messages::-webkit-scrollbar-thumb{background:var(--border2);border-radius:2px}
.welcome{display:flex;flex-direction:column;align-items:center;justify-content:center;
         flex:1;text-align:center;padding:30px 20px;gap:14px}
.welcome-icon{width:60px;height:60px;
              background:linear-gradient(135deg,rgba(59,130,246,.2),rgba(13,148,136,.2));
              border:1px solid var(--border2);border-radius:18px;
              display:flex;align-items:center;justify-content:center;font-size:28px}
.welcome h2{font-family:'Instrument Serif',serif;font-size:24px;font-weight:400;letter-spacing:-.5px}
.welcome p{font-size:13px;color:var(--muted2);max-width:380px;line-height:1.7}
.offline-badge{display:inline-flex;align-items:center;gap:5px;padding:4px 10px;
               background:rgba(16,185,129,.12);border:1px solid rgba(16,185,129,.3);
               border-radius:20px;font-size:11px;font-weight:500;color:#10b981}
.quick-btns{display:flex;flex-wrap:wrap;gap:7px;justify-content:center;max-width:520px}
.qbtn{padding:6px 13px;background:var(--surface2);border:1px solid var(--border2);
      border-radius:20px;font-size:12px;color:var(--muted2);cursor:pointer;
      transition:all .2s;font-family:'DM Sans',sans-serif}
.qbtn:hover{background:var(--border2);color:var(--text);border-color:var(--accent)}
.msg{display:flex;gap:9px;max-width:88%;animation:mIn .2s ease}
@keyframes mIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}
.msg.user{align-self:flex-end;flex-direction:row-reverse}
.msg.bot{align-self:flex-start}
.av{width:30px;height:30px;border-radius:9px;display:flex;align-items:center;
    justify-content:center;font-size:14px;flex-shrink:0}
.av.bot-av{background:linear-gradient(135deg,#3b82f6,#0d9488)}
.av.user-av{background:var(--surface2);border:1px solid var(--border2);
            font-size:12px;color:var(--muted2)}
.bubble{padding:11px 15px;border-radius:13px;line-height:1.65;font-size:14px}
.msg.user .bubble{background:var(--accent);color:#fff;border-bottom-right-radius:3px}
.msg.bot  .bubble{background:var(--surface2);border:1px solid var(--border);
                  color:var(--text);border-bottom-left-radius:3px}
.bubble p{margin-bottom:7px}.bubble p:last-child{margin-bottom:0}
.bubble ul{padding-left:16px;margin:5px 0}.bubble li{margin-bottom:3px}
.bubble strong{font-weight:500;color:#93c5fd}
.msg.user .bubble strong{color:#fff;font-weight:600}
.typing{display:flex;align-items:center;gap:4px;padding:11px 15px;
        background:var(--surface2);border:1px solid var(--border);
        border-radius:13px;border-bottom-left-radius:3px;width:fit-content}
.tdot{width:6px;height:6px;border-radius:50%;background:var(--muted);animation:tb 1.2s infinite}
.tdot:nth-child(2){animation-delay:.2s}.tdot:nth-child(3){animation-delay:.4s}
@keyframes tb{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-5px);background:var(--accent2)}}
.suggestions{display:flex;gap:7px;overflow-x:auto;padding:8px 16px;flex-shrink:0}
.suggestions::-webkit-scrollbar{display:none}
.sbtn{white-space:nowrap;padding:5px 11px;background:var(--surface2);
      border:1px solid var(--border2);border-radius:14px;font-size:12px;
      color:var(--muted2);cursor:pointer;transition:all .2s;
      font-family:'DM Sans',sans-serif;flex-shrink:0}
.sbtn:hover{background:var(--border2);color:var(--text);border-color:var(--accent)}
.input-area{padding:10px 16px 18px;flex-shrink:0}
.input-wrap{display:flex;align-items:flex-end;gap:9px;background:var(--surface2);
            border:1px solid var(--border2);border-radius:var(--radius);
            padding:9px 9px 9px 14px;transition:border-color .2s}
.input-wrap:focus-within{border-color:var(--accent);box-shadow:0 0 0 3px rgba(59,130,246,.08)}
#user-input{flex:1;background:transparent;border:none;outline:none;color:var(--text);
            font-family:'DM Sans',sans-serif;font-size:14px;resize:none;
            max-height:100px;line-height:1.5;overflow-y:auto}
#user-input::placeholder{color:var(--muted)}
#send-btn{width:34px;height:34px;background:var(--accent);border:none;border-radius:9px;
          cursor:pointer;display:flex;align-items:center;justify-content:center;
          transition:all .2s;flex-shrink:0}
#send-btn:hover{background:var(--accent2);transform:scale(1.05)}
#send-btn:disabled{opacity:.4;cursor:not-allowed;transform:none}
#send-btn svg{width:15px;height:15px;fill:white}
.hint{font-size:11px;color:var(--muted);text-align:center;margin-top:7px}
.disclaimer{font-size:11px;color:var(--muted);text-align:center;
            padding:5px 16px 0;line-height:1.5;flex-shrink:0}
</style>
</head>
<body>

<div class="topbar">
  <div class="brand">
    <div class="brand-icon">🫁</div>
    <div>
      <div class="brand-name">MedBot</div>
      <div class="brand-sub">Lung Health Assistant · Works Offline</div>
    </div>
  </div>
  <div class="status-row">
    <div class="dot-live"></div><span>Online</span>
  </div>
  <a href="/" class="back-link">← Back to Detector</a>
  <a href="/find-doctors" target="_blank" style="font-size:12px;color:#14b8a6;text-decoration:none;padding:6px 12px;border:1px solid #14b8a6;border-radius:8px;margin-left:6px">📍 Find Doctors</a>
</div>

<div id="diag-banner"></div>

<div class="main">
  <div id="messages">
    <div class="welcome" id="welcome-screen">
      <div class="welcome-icon">🩺</div>
      <h2>Hello, I'm MedBot</h2>
      <div class="offline-badge">✓ No API key needed · Works offline</div>
      <p>I can answer your questions about your lung X-ray diagnosis, symptoms, treatment, and what to do next.</p>
      <div class="quick-btns">
        <button class="qbtn" onclick="ask('What does my diagnosis mean?')">What does my diagnosis mean?</button>
        <button class="qbtn" onclick="ask('What are the symptoms?')">What are the symptoms?</button>
        <button class="qbtn" onclick="ask('Is this contagious?')">Is this contagious?</button>
        <button class="qbtn" onclick="ask('What treatment is given?')">What treatment is given?</button>
        <button class="qbtn" onclick="ask('When should I go to the hospital?')">When to go to hospital?</button>
        <button class="qbtn" onclick="ask('How long does recovery take?')">How long to recover?</button>
        <button class="qbtn" onclick="ask('What food should I eat?')">What food should I eat?</button>
        <button class="qbtn" onclick="ask('What does the confidence score mean?')">What is confidence score?</button>
      </div>
    </div>
  </div>

  <div class="suggestions" id="sugs" style="display:none">
    <button class="sbtn" onclick="ask('When should I go to the hospital?')">When to go to hospital?</button>
    <button class="sbtn" onclick="ask('How long does recovery take?')">How long to recover?</button>
    <button class="sbtn" onclick="ask('Is it safe to be around my family?')">Safe around family?</button>
    <button class="sbtn" onclick="ask('What tests will the doctor do?')">What tests at doctor?</button>
    <button class="sbtn" onclick="ask('What food should I eat during recovery?')">Foods for recovery?</button>
    <button class="sbtn" onclick="ask('Can I exercise?')">Can I exercise?</button>
    <button class="sbtn" onclick="ask('How to prevent spreading to others?')">How to prevent spread?</button>
  </div>

  <div class="disclaimer">MedBot is an AI assistant. Always consult a licensed doctor for medical decisions.</div>
  <div class="input-area">
    <div class="input-wrap">
      <textarea id="user-input" placeholder="Ask about your diagnosis, symptoms, treatment..." rows="1"
        onkeydown="handleKey(event)" oninput="resize(this)"></textarea>
      <button id="send-btn" onclick="sendMsg()">
        <svg viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>
      </button>
    </div>
    <div class="hint">Press Enter to send · Shift+Enter for new line</div>
  </div>
</div>

<script>
const p = new URLSearchParams(window.location.search);
const diagCls  = p.get('diagnosis')  || '';
const diagConf = p.get('confidence') || '';

if (diagCls) {
  const b = document.getElementById('diag-banner');
  b.style.display = 'block';
  b.innerHTML = `Current diagnosis: <span>${diagCls.replace(/_/g,' ')}</span>&nbsp;·&nbsp;Confidence: <span>${parseFloat(diagConf||0).toFixed(1)}%</span>&nbsp;·&nbsp;Ask me anything about this result.`;
}

function resize(el){el.style.height='auto';el.style.height=Math.min(el.scrollHeight,100)+'px'}
function handleKey(e){if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();sendMsg()}}
function ask(t){document.getElementById('user-input').value=t;sendMsg()}

function addMsg(role, text){
  const w=document.getElementById('welcome-screen'); if(w) w.remove();
  const msgs=document.getElementById('messages');
  const div=document.createElement('div'); div.className=`msg ${role}`;
  const av=document.createElement('div');
  av.className=`av ${role==='bot'?'bot-av':'user-av'}`;
  av.textContent=role==='bot'?'🤖':'👤';
  const bub=document.createElement('div'); bub.className='bubble';

  // Format text: bold **text**, bullets, paragraphs
  let html='', inList=false;
  const lines=text.split('\\n').filter(l=>l.trim());
  lines.forEach(line=>{
    const t=line.trim();
    if(t.startsWith('- ')||t.startsWith('• ')){
      if(!inList){html+='<ul>';inList=true}
      html+=`<li>${fmt(t.replace(/^[-•]\\s*/,''))}</li>`;
    } else {
      if(inList){html+='</ul>';inList=false}
      html+=`<p>${fmt(t)}</p>`;
    }
  });
  if(inList) html+='</ul>';
  bub.innerHTML=html;
  div.appendChild(av); div.appendChild(bub);
  msgs.appendChild(div); msgs.scrollTop=msgs.scrollHeight;
}

function fmt(t){
  return t.replace(/\\*\\*(.+?)\\*\\*/g,'<strong>$1</strong>');
}

function showTyping(){
  const w=document.getElementById('welcome-screen'); if(w) w.remove();
  const msgs=document.getElementById('messages');
  const div=document.createElement('div'); div.className='msg bot'; div.id='typing';
  const av=document.createElement('div'); av.className='av bot-av'; av.textContent='🤖';
  const t=document.createElement('div'); t.className='typing';
  t.innerHTML='<div class="tdot"></div><div class="tdot"></div><div class="tdot"></div>';
  div.appendChild(av); div.appendChild(t);
  msgs.appendChild(div); msgs.scrollTop=msgs.scrollHeight;
}
function hideTyping(){const e=document.getElementById('typing');if(e)e.remove()}

async function sendMsg(){
  const input=document.getElementById('user-input');
  const text=input.value.trim(); if(!text) return;
  input.value=''; input.style.height='auto';
  document.getElementById('send-btn').disabled=true;
  document.getElementById('sugs').style.display='none';
  addMsg('user', text);
  showTyping();

  try{
    const res=await fetch('/chatbot/ask',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({message:text, diagnosis:diagCls})
    });
    const data=await res.json();
    hideTyping();
    addMsg('bot', data.reply||'Sorry, I could not understand that. Please try again.');
    document.getElementById('sugs').style.display='flex';
  } catch(e){
    hideTyping();
    addMsg('bot','Sorry, something went wrong. Please refresh the page and try again.');
  } finally{
    document.getElementById('send-btn').disabled=false;
    input.focus();
  }
}
</script>
</body>
</html>"""


# =============================================================================
# ROUTES
# =============================================================================

@chatbot_bp.route('/chatbot')
def chatbot_page():
    return render_template_string(CHATBOT_HTML)


@chatbot_bp.route('/chatbot/ask', methods=['POST'])
def chatbot_ask():
    """
    Receives user message + diagnosis, returns a rule-based response.
    No external API needed — 100% offline.

    Request:  { "message": "...", "diagnosis": "Bacterial_Pneumonia" }
    Response: { "reply": "..." }
    """
    try:
        data      = request.get_json()
        message   = data.get('message', '').strip()
        diagnosis = data.get('diagnosis', None)

        if not message:
            return jsonify({'reply': 'Please type a question and I will answer it!'})

        reply = get_response(message, diagnosis)
        return jsonify({'reply': reply})

    except Exception as e:
        return jsonify({'reply': f'Error: {str(e)}. Please try again.'})