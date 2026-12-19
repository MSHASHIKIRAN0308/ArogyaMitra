import { Language } from "@/types/chat";

export const UI_COPY: Record<
  Language,
  {
    tagline: string;
    welcomeMessage: string;
    disclaimer: string;
    newChat: string;
    recentConversations: string;
    noConversations: string;
    navChat: string;
    navProfile: string;
    navReports: string;
    navSettings: string;
    guestUser: string;
    personalHealthSpace: string;
    apiDbConnected: string;
    checkStatus: string;
    inputPlaceholder: string;
    send: string;
    attachReport: string;
    voiceInputTitle: string;
    voiceInputNotice: string;
    uploadedDocFallback: string;
    suggestedTitle: string;
    suggestedQuestions: string[];
    stage2NoticeTitle: string;
    stage2NoticeBody: string;
    stage3RetryError: string;
    uiOnlyBadge: string;
    copy: string;
    copied: string;
    retry: string;
    processing: string;
    profile: {
      title: string;
      subtitle: string;
      badge: string;
      basicInfo: string;
      fullName: string;
      fullNamePlaceholder: string;
      ageGroup: string;
      selectAgeGroup: string;
      ageOptions: { value: string; label: string }[];
      bloodGroup: string;
      selectBloodGroup: string;
      healthHistory: string;
      conditionsLabel: string;
      conditionsPlaceholder: string;
      allergiesLabel: string;
      allergiesPlaceholder: string;
      medicationsLabel: string;
      medicationsPlaceholder: string;
      add: string;
      consentTitle: string;
      consentText: string;
      storageNote: string;
      saveButton: string;
      savedButton: string;
    };
    reports: {
      title: string;
      subtitle: string;
      badge: string;
      dropTitle: string;
      dropSubtitle: string;
      chooseFiles: string;
      selectedTitle: string;
      emptyState: string;
      addedAt: string;
      uiOnlyStatus: string;
    };
    settings: {
      title: string;
      subtitle: string;
      languageSection: string;
      englishTitle: string;
      englishDesc: string;
      teluguTitle: string;
      teluguDesc: string;
      connectivitySection: string;
      refresh: string;
      fastapiLabel: string;
      supabaseLabel: string;
      checking: string;
      offline: string;
      connected: string;
      waiting: string;
      unknown: string;
      checkBackendHint: string;
      safetyTitle: string;
      safetyBody: string;
    };
  }
> = {
  en: {
    tagline: "Your Intelligent Health Companion.",
    welcomeMessage:
      "Hello! I'm ArogyaMitra. I'm here to help you understand your health, medical reports and health-related questions. How can I help you today?",
    disclaimer:
      "ArogyaMitra is an educational healthcare assistant, not a replacement for professional medical care. In an emergency, contact local emergency services immediately.",
    newChat: "New Chat",
    recentConversations: "Recent Conversations",
    noConversations: "No recent conversations yet.",
    navChat: "Chat",
    navProfile: "Health Profile",
    navReports: "Medical Reports",
    navSettings: "Settings",
    guestUser: "Guest User",
    personalHealthSpace: "Personal Health Space",
    apiDbConnected: "API & DB Connected",
    checkStatus: "Check Status",
    inputPlaceholder:
      "Ask a health question, describe symptoms, or upload a report...",
    send: "Send",
    attachReport: "Attach PDF or image report",
    voiceInputTitle: "Voice Input (UI Preview)",
    voiceInputNotice:
      "Voice input (Speech-to-Text) UI is ready; audio processing will be connected in a later stage.",
    uploadedDocFallback: "Uploaded medical document(s)",
    suggestedTitle: "How can I help you today?",
    suggestedQuestions: [
      "Explain my medical report.",
      "Help me understand my blood test.",
      "Explain a medical condition in simple language.",
      "What does this medical term mean?",
    ],
    stage2NoticeTitle: "Stage 2 Frontend Preview",
    stage2NoticeBody:
      "Your message was received in the UI. Live AI responses and streaming will be connected in Stage 3 (no simulated medical answers are generated here).",
    stage3RetryError:
      "AI response endpoint (/chat) is not connected yet — Stage 3 will enable live AI replies.",
    uiOnlyBadge: "UI Preview",
    copy: "Copy",
    copied: "Copied",
    retry: "Retry",
    processing: "Processing...",
    profile: {
      title: "Personal Health Profile & History",
      subtitle: "Manage your health context for personalized explanations.",
      badge: "UI Preview · DB Sync in Stage 5",
      basicInfo: "Basic Information",
      fullName: "Full Name",
      fullNamePlaceholder: "Enter your name",
      ageGroup: "Age Group",
      selectAgeGroup: "Select age group",
      ageOptions: [
        { value: "18-29", label: "18–29 years" },
        { value: "30-44", label: "30–44 years" },
        { value: "45-59", label: "45–59 years" },
        { value: "60+", label: "60+ years" },
      ],
      bloodGroup: "Blood Group",
      selectBloodGroup: "Select blood group",
      healthHistory: "Health History",
      conditionsLabel: "Existing Health Conditions",
      conditionsPlaceholder: "e.g., Type 2 Diabetes, Hypertension",
      allergiesLabel: "Known Allergies",
      allergiesPlaceholder: "e.g., Penicillin, Peanuts",
      medicationsLabel: "Current Medications",
      medicationsPlaceholder: "e.g., Metformin 500mg",
      add: "Add",
      consentTitle: "Memory Consent:",
      consentText:
        "Allow ArogyaMitra to remember my health profile to personalize future explanations. You can edit or delete this information anytime.",
      storageNote:
        "Stored in browser state for Stage 2; Supabase RLS sync arrives in Stage 5.",
      saveButton: "Save Profile (UI Preview)",
      savedButton: "Updated Locally",
    },
    reports: {
      title: "Medical Reports & Prescriptions",
      subtitle:
        "Upload lab reports, blood tests, or prescriptions (PDF & images).",
      badge: "UI Preview · OCR & AI Analysis in Stage 4",
      dropTitle: "Drag and drop your PDF or image report here",
      dropSubtitle:
        "Supports PDF, PNG, JPG, JPEG (processed locally in UI for Stage 2)",
      chooseFiles: "Choose Files",
      selectedTitle: "Selected Reports",
      emptyState: "No medical reports selected yet.",
      addedAt: "Added at",
      uiOnlyStatus: "UI-only (not uploaded to server)",
    },
    settings: {
      title: "Settings & System Status",
      subtitle:
        "Manage language preferences and verify backend connectivity.",
      languageSection: "Language Preference",
      englishTitle: "English",
      englishDesc: "Default interface & medical explanations",
      teluguTitle: "తెలుగు (Telugu)",
      teluguDesc: "తెలుగు ఇంటర్‌ఫేస్ మరియు ఆరోగ్య సహాయం",
      connectivitySection: "Backend & Database Connectivity",
      refresh: "Refresh",
      fastapiLabel: "FastAPI Backend",
      supabaseLabel: "Supabase PostgreSQL",
      checking: "Checking...",
      offline: "Offline",
      connected: "Connected",
      waiting: "Waiting...",
      unknown: "Unknown",
      checkBackendHint: "Check backend connection.",
      safetyTitle: "Healthcare Safety & Privacy",
      safetyBody:
        "ArogyaMitra provides educational health information only. It does not provide medical diagnoses or replace licensed clinicians.",
    },
  },
  te: {
    tagline: "మీ తెలివైన ఆరోగ్య సహాయకుడు.",
    welcomeMessage:
      "నమస్కారం! నేను ఆరోగ్యమిత్ర. మీ ఆరోగ్యం, వైద్య నివేదికలు మరియు ఆరోగ్య సంబంధిత ప్రశ్నలను సులభంగా అర్థం చేసుకోవడానికి నేను సహాయం చేస్తాను. ఈరోజు నేను మీకు ఎలా సహాయపడగలను?",
    disclaimer:
      "ఆరోగ్యమిత్ర విద్యాపరమైన ఆరోగ్య సహాయకుడు మాత్రమే; ఇది వైద్యుని సలహాకు ప్రత్యామ్నాయం కాదు. అత్యవసర పరిస్థితుల్లో వెంటనే అత్యవసర సేవలను సంప్రదించండి.",
    newChat: "కొత్త చాట్",
    recentConversations: "ఇటీవలి సంభాషణలు",
    noConversations: "ఇంకా సంభాషణలు లేవు.",
    navChat: "చాట్",
    navProfile: "ఆరోగ్య ప్రొఫైల్",
    navReports: "వైద్య నివేదికలు",
    navSettings: "సెట్టింగ్‌లు",
    guestUser: "అతిథి వినియోగదారు",
    personalHealthSpace: "వ్యక్తిగత ఆరోగ్య స్థలం",
    apiDbConnected: "API & DB అనుసంధానం అయింది",
    checkStatus: "స్థితి చూడండి",
    inputPlaceholder:
      "మీ ఆరోగ్య ప్రశ్న అడగండి లేదా వైద్య నివేదికను జతచేయండి...",
    send: "పంపండి",
    attachReport: "PDF లేదా చిత్రం జతచేయండి",
    voiceInputTitle: "వాయిస్ ఇన్‌పుట్ (UI ప్రివ్యూ)",
    voiceInputNotice:
      "వాయిస్ ఇన్‌పుట్ (స్పీచ్-టు-టెక్స్ట్) UI సిద్ధంగా ఉంది; ఆడియో ప్రాసెసింగ్ తదుపరి దశలో అనుసంధానించబడుతుంది.",
    uploadedDocFallback: "అప్‌లోడ్ చేసిన వైద్య పత్రం(లు)",
    suggestedTitle: "ఈరోజు నేను మీకు ఎలా సహాయపడగలను?",
    suggestedQuestions: [
      "నా వైద్య నివేదికను వివరించండి.",
      "నా రక్త పరీక్ష ఫలితాలను అర్థం చేసుకోవడానికి సహాయం చేయండి.",
      "ఒక వ్యాధి గురించి సులభమైన భాషలో వివరించండి.",
      "ఈ వైద్య పదం యొక్క అర్థం ఏమిటి?",
    ],
    stage2NoticeTitle: "స్టేజ్ 2 ఫ్రంటెండ్ ప్రివ్యూ",
    stage2NoticeBody:
      "మీ సందేశం UIలో స్వీకరించబడింది. స్టేజ్ 3లో లైవ్ AI సమాధానాలు అనుసంధానించబడతాయి (నకిలీ వైద్య సమాధానాలు ఇవ్వబడవు).",
    stage3RetryError:
      "AI సమాధాన ఎండ్‌పాయింట్ (/chat) ఇంకా అనుసంధానించబడలేదు — స్టేజ్ 3లో లైవ్ AI సమాధానాలు ప్రారంభించబడతాయి.",
    uiOnlyBadge: "UI ప్రివ్యూ",
    copy: "కాపీ",
    copied: "కాపీ అయింది",
    retry: "మళ్లీ ప్రయత్నించండి",
    processing: "ప్రాసెస్ అవుతోంది...",
    profile: {
      title: "వ్యక్తిగత ఆరోగ్య ప్రొఫైల్ & చరిత్ర",
      subtitle:
        "వ్యక్తిగతీకరించిన వివరణల కోసం మీ ఆరోగ్య వివరాలను నిర్వహించండి.",
      badge: "UI ప్రివ్యూ · స్టేజ్ 5లో DB సింక్",
      basicInfo: "ప్రాథమిక సమాచారం",
      fullName: "పూర్తి పేరు",
      fullNamePlaceholder: "మీ పేరు నమోదు చేయండి",
      ageGroup: "వయస్సు వర్గం",
      selectAgeGroup: "వయస్సు వర్గాన్ని ఎంచుకోండి",
      ageOptions: [
        { value: "18-29", label: "18–29 సంవత్సరాలు" },
        { value: "30-44", label: "30–44 సంవత్సరాలు" },
        { value: "45-59", label: "45–59 సంవత్సరాలు" },
        { value: "60+", label: "60+ సంవత్సరాలు" },
      ],
      bloodGroup: "రక్త వర్గం",
      selectBloodGroup: "రక్త వర్గాన్ని ఎంచుకోండి",
      healthHistory: "ఆరోగ్య చరిత్ర",
      conditionsLabel: "ప్రస్తుత ఆరోగ్య సమస్యలు",
      conditionsPlaceholder: "ఉదా., మధుమేహం, రక్తపోటు",
      allergiesLabel: "తెలిసిన అలెర్జీలు",
      allergiesPlaceholder: "ఉదా., పెన్సిలిన్, వేరుశనగ",
      medicationsLabel: "ప్రస్తుత మందులు",
      medicationsPlaceholder: "ఉదా., మెట్‌ఫార్మిన్ 500mg",
      add: "జోడించు",
      consentTitle: "మెమరీ సమ్మతి:",
      consentText:
        "భవిష్యత్తులో మెరుగైన వివరణల కోసం ఆరోగ్యమిత్ర నా ఆరోగ్య ప్రొఫైల్‌ను గుర్తుంచుకోవడానికి అనుమతించండి. మీరు ఎప్పుడైనా దీనిని మార్చవచ్చు లేదా తొలగించవచ్చు.",
      storageNote:
        "స్టేజ్ 2 కోసం బ్రౌజర్‌లో మాత్రమే సేవ్ చేయబడుతుంది; స్టేజ్ 5లో Supabase RLS సింక్ వస్తుంది.",
      saveButton: "ప్రొఫైల్ సేవ్ చేయండి (UI ప్రివ్యూ)",
      savedButton: "స్థానికంగా నవీకరించబడింది",
    },
    reports: {
      title: "వైద్య నివేదికలు & ప్రిస్క్రిప్షన్లు",
      subtitle:
        "ల్యాబ్ నివేదికలు, రక్త పరీక్షలు లేదా ప్రిస్క్రిప్షన్లను (PDF & చిత్రాలు) ఎంచుకోండి.",
      badge: "UI ప్రివ్యూ · స్టేజ్ 4లో OCR & AI విశ్లేషణ",
      dropTitle: "మీ PDF లేదా చిత్ర నివేదికను ఇక్కడ డ్రాగ్ చేసి వదలండి",
      dropSubtitle:
        "PDF, PNG, JPG, JPEG కు మద్దతు ఉంది (స్టేజ్ 2 కోసం UIలో మాత్రమే)",
      chooseFiles: "ఫైళ్లను ఎంచుకోండి",
      selectedTitle: "ఎంచుకున్న నివేదికలు",
      emptyState: "ఇంకా వైద్య నివేదికలు ఎంచుకోబడలేదు.",
      addedAt: "జోడించిన సమయం",
      uiOnlyStatus: "UI-మాత్రమే (సర్వర్‌కు అప్‌లోడ్ కాలేదు)",
    },
    settings: {
      title: "సెట్టింగ్‌లు & సిస్టమ్ స్థితి",
      subtitle:
        "భాషా ప్రాధాన్యతలను నిర్వహించండి మరియు బ్యాకెండ్ కనెక్టివిటీని తనిఖీ చేయండి.",
      languageSection: "భాషా ప్రాధాన్యత",
      englishTitle: "English (ఇంగ్లీష్)",
      englishDesc: "డిఫాల్ట్ ఇంటర్‌ఫేస్ మరియు వైద్య వివరణలు",
      teluguTitle: "తెలుగు",
      teluguDesc: "తెలుగు ఇంటర్‌ఫేస్ మరియు ఆరోగ్య సహాయం",
      connectivitySection: "బ్యాకెండ్ & డేటాబేస్ కనెక్టివిటీ",
      refresh: "రిఫ్రెష్",
      fastapiLabel: "FastAPI బ్యాకెండ్",
      supabaseLabel: "Supabase PostgreSQL",
      checking: "తనిఖీ చేస్తోంది...",
      offline: "ఆఫ్‌లైన్",
      connected: "కనెక్ట్ అయింది",
      waiting: "వేచి ఉంది...",
      unknown: "తెలియదు",
      checkBackendHint: "బ్యాకెండ్ కనెక్షన్‌ను తనిఖీ చేయండి.",
      safetyTitle: "ఆరోగ్య భద్రత & గోప్యత",
      safetyBody:
        "ఆరోగ్యమిత్ర విద్యాపరమైన ఆరోగ్య సమాచారాన్ని మాత్రమే అందిస్తుంది. ఇది వైద్య నిర్ధారణ చేయదు లేదా వైద్యులకు ప్రత్యామ్నాయం కాదు.",
    },
  },
};
