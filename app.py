"""AgriSense: a smart farming decision support dashboard."""

from io import BytesIO
from pathlib import Path
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from html import escape as html_escape
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import pandas as pd
import plotly.express as px
import streamlit as st


ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "CROP DATA.csv"
PRIOR_DAY_DATA = ROOT / "CROP DATA 2026-10-14.csv"
PROTECTION_CATALOG = ROOT / "crop_protection_catalog.csv"
BRAND_COMPARISON_CATALOG = ROOT / "crop_brand_comparisons.csv"
ADVISORY_GUIDANCE = ROOT / "crop_advisory_guidance.csv"
MUP_USE_CATALOG = ROOT / "mup_registered_uses.csv"
DATASET_PEST_MATCHES = ROOT / "dataset_pest_name_matches.csv"
FERTILIZER_PRODUCT_CATALOG = ROOT / "fertilizer_product_catalog.csv"
USER_DB = ROOT / "app_users.sqlite3"
PASSWORD_ROUNDS = 310_000

HINDI = {
    "🌾 AgriSense": "🌾 AgriSense",
    "AgriSense helps farmers compare local mandi prices and see weather-aware planning guidance.": "AgriSense किसानों को स्थानीय मंडी भाव की तुलना और मौसम आधारित योजना संकेत देखने में मदद करता है।",
    "How to use this dashboard": "इस डैशबोर्ड का उपयोग कैसे करें",
    "How to use": "कैसे उपयोग करें",
    "Hide guide": "गाइड छिपाएँ",
    "Choose your crop, then select the state, district, and variety you want to compare.": "अपनी फसल चुनें, फिर तुलना के लिए राज्य, जिला और किस्म चुनें।",
    "Compare the reported mandi prices and the weather guide for your home district.": "मंडी के बताए भाव और अपने जिले के मौसम आधारित भाव-संकेत की तुलना करें।",
    "Review the latest published mandi reports and the historical price chart.": "मंडी की नवीनतम प्रकाशित रिपोर्ट और पुराने भावों का चार्ट देखें।",
    "Use the download button to save the market comparison as a CSV file.": "मंडी की तुलना CSV फ़ाइल में सहेजने के लिए डाउनलोड बटन दबाएँ।",
    "Weather guide": "मौसम आधारित संकेत",
    "The weather guide is an illustrative planning aid, not an official mandi quote. Check the reported price and local conditions before making a sale decision.": "मौसम आधारित संकेत केवल योजना बनाने में मदद के लिए है, यह मंडी का आधिकारिक भाव नहीं है। बिक्री का निर्णय लेने से पहले बताए गए भाव और स्थानीय स्थिति जाँचें।",
    "Language / भाषा": "भाषा / Language",
    "English": "English",
    "हिन्दी": "हिन्दी",
    "AGRISENSE · SMART FARMING": "AgriSense · स्मार्ट खेती",
    "Welcome back": "वापसी पर स्वागत है",
    "Your dashboard is set up for **{crop}** in **{district}, {state}**.": "आपका डैशबोर्ड **{district}, {state}** में **{crop}** के लिए तैयार है।",
    "🌙 Dark mode": "🌙 डार्क मोड",
    "Signed in as": "साइन इन किया है",
    "Sign out": "साइन आउट",
    "Your farm profile": "आपकी खेती की जानकारी",
    "Edit farm profile": "खेती की जानकारी बदलें",
    "acres": "एकड़",
    "water": "पानी",
    "Soil": "मिट्टी",
    "Filters": "फ़िल्टर",
    "Crop / commodity": "फसल / वस्तु",
    "Choose the crop to compare across mandis.": "मंडियों की तुलना के लिए फसल चुनें।",
    "State": "राज्य",
    "District": "जिला",
    "Variety": "किस्म",
    "Latest data date": "नवीनतम डेटा की तारीख",
    "Latest available report date": "नवीनतम उपलब्ध रिपोर्ट की तारीख",
    "Last 30 days price trend": "पिछले 30 दिनों का भाव रुझान",
    "Reported state-average modal prices from the Mandi API; dates follow published mandi arrivals.": "मंडी API के रिपोर्ट किए गए राज्य-औसत भाव; तारीख़ें मंडी में प्रकाशित आवक रिपोर्ट के अनुसार हैं।",
    "Live 30-day history is unavailable. Showing only the saved price dates.": "लाइव 30-दिन का इतिहास उपलब्ध नहीं है। केवल सहेजी गई भाव तारीख़ें दिखाई जा रही हैं।",
    "Price source": "भाव का स्रोत",
    "Mandi API": "मंडी API",
    "Bundled snapshot": "संग्रहीत रिपोर्ट",
    "Current mandi reports are unavailable for some selected filters. Rows marked Bundled snapshot use the saved dataset date shown in the table.": "कुछ चुने हुए फ़िल्टर के लिए वर्तमान मंडी रिपोर्ट उपलब्ध नहीं है। संग्रहीत रिपोर्ट के रूप में चिह्नित पंक्तियाँ तालिका में सहेजे गए डेटा की तारीख़ दिखाती हैं।",
    "The latest published mandi reports are shown where available. Report dates can differ by mandi because arrivals are published on different schedules.": "जहाँ उपलब्ध हैं वहाँ नवीनतम प्रकाशित मंडी रिपोर्ट दिखाई गई हैं। आवक अलग समय पर प्रकाशित होने से मंडियों की रिपोर्ट तारीख़ अलग हो सकती है।",
    "Markets in view": "दिखाई गई मंडियाँ",
    "Average modal price": "औसत मंडी भाव",
    "Records in view": "दिखाई गई प्रविष्टियाँ",
    "Market comparison: {crop}": "मंडी तुलना: {crop}",
    "No records match these filters. Try selecting another state or district in the sidebar.": "इन फ़िल्टर से कोई रिकॉर्ड नहीं मिला। साइडबार में दूसरा राज्य या जिला चुनें।",
    "⭐ Best mandi match for your filters": "⭐ आपके फ़िल्टर के अनुसार उपयुक्त मंडी",
    "Weather-adjusted guide": "मौसम आधारित भाव-संकेत",
    "Data date": "डेटा की तारीख",
    "Based on a reported mandi price of ₹{price:,.0f}/quintal. Weather signal: {reason}. This is a planning guide, not a market quote.": "बताया गया मंडी भाव ₹{price:,.0f}/क्विंटल है। मौसम संकेत: {reason}। यह केवल योजना के लिए है, वास्तविक मंडी भाव नहीं।",
    "Your home district has no matching record in this data view. Showing the highest reported price in your selected filters for {crop}. Compare transport, quality, and arrivals before choosing a market.": "आपके गृह जिले का रिकॉर्ड इस दृश्य में नहीं है। चुने गए फ़िल्टर में {crop} का सबसे अधिक बताया गया भाव दिखाया गया है। मंडी चुनने से पहले परिवहन, गुणवत्ता और आवक की तुलना करें।",
    "Price range in selected markets: ₹{low:,.0f}–₹{high:,.0f}/quintal.": "चुनी गई मंडियों में भाव की सीमा: ₹{low:,.0f}–₹{high:,.0f}/क्विंटल।",
    "Highest mandi prices · ₹ per quintal": "सबसे अधिक मंडी भाव · ₹ प्रति क्विंटल",
    "Price guide (₹ per quintal)": "भाव संकेत (₹ प्रति क्विंटल)",
    "Weather guide applies only to your home district. Rule of thumb: +1.5% for 5–19 mm forecast rain, +3% for 20+ mm, and +1% for forecast highs of 38°C or more. Signal: {reason}. Other districts show reported prices unchanged.": "मौसम संकेत केवल आपके गृह जिले पर लागू है। अनुमानित नियम: 5–19 मिमी बारिश पर +1.5%, 20 मिमी या अधिक पर +3%, और 38°C या अधिक तापमान पर +1%। संकेत: {reason}। अन्य जिलों के बताए गए भाव नहीं बदले गए हैं।",
    "Download filtered market comparison (CSV)": "फ़िल्टर की गई मंडी तुलना डाउनलोड करें (CSV)",
    "Price movement since the previous report": "पिछली रिपोर्ट से भाव में बदलाव",
    "Compares matching market, crop, variety, and grade records from {start} to {end}. This is historical movement, not a forecast.": "{start} से {end} तक समान मंडी, फसल, किस्म और ग्रेड के रिकॉर्ड की तुलना। यह पुराने भावों का बदलाव है, पूर्वानुमान नहीं।",
    "Markets matched": "मिलान की गई मंडियाँ",
    "Prices higher": "भाव बढ़े",
    "Prices lower": "भाव घटे",
    "Unchanged": "कोई बदलाव नहीं",
    "No like-for-like market records are available to compare with the previous report.": "पिछली रिपोर्ट से तुलना के लिए समान मंडी रिकॉर्ड उपलब्ध नहीं हैं।",
    "Latest published mandi prices": "मंडी के नवीनतम प्रकाशित भाव",
    "Price history": "भावों का इतिहास",
    "Historical chart appears when multiple reporting dates are available.": "एक से अधिक रिपोर्ट तारीखें उपलब्ध होने पर पुराने भावों का चार्ट दिखेगा।",
    "Arrival date": "आवक की तारीख",
    "Modal price (₹/quintal)": "मंडी भाव (₹/क्विंटल)",
    "History date range": "इतिहास की तारीख़ सीमा",
    "Average modal price (₹/quintal)": "औसत मंडी भाव (₹/क्विंटल)",
    "Decision support only. Market prices vary; verify current prices with the selected mandi.": "यह जानकारी निर्णय में सहायता के लिए है। मंडी भाव बदलते रहते हैं; चुनी हुई मंडी से वर्तमान भाव की पुष्टि करें।",
    "Let’s set up your farm profile": "आइए, आपकी खेती की जानकारी भरें",
    "A few details help us start with the right crop, local mandi prices, and weather location.": "कुछ जानकारी से सही फसल, स्थानीय मंडी भाव और मौसम का स्थान चुनने में मदद मिलेगी।",
    "Your state": "आपका राज्य",
    "Your district": "आपका जिला",
    "Main crop you want to track": "जिस फसल के भाव देखना चाहते हैं",
    "Farm size (acres)": "खेत का आकार (एकड़)",
    "Water access": "सिंचाई की सुविधा",
    "Soil type (if known)": "मिट्टी का प्रकार (यदि पता हो)",
    "Save profile and continue": "जानकारी सहेजें और आगे बढ़ें",
    "Your profile is saved with your account. You can change it later from the sidebar.": "आपकी जानकारी खाते में सहेजी गई है। आप इसे बाद में साइडबार से बदल सकते हैं।",
    "Latest published mandi prices": "मंडी के नवीनतम प्रकाशित भाव",
    "Mandi API · checked every 5 minutes · prices change when new mandi reports are published.": "मंडी API · हर 5 मिनट में जाँच · नई मंडी रिपोर्ट आने पर भाव बदलते हैं।",
    "Refresh now": "अभी रीफ़्रेश करें",
    "Price report state": "भाव रिपोर्ट का राज्य",
    "All districts": "सभी जिले",
    "All varieties": "सभी किस्में",
    "Latest available": "नवीनतम उपलब्ध",
    "Mandi": "मंडी",
    "Price history": "भावों का इतिहास",
    "Mandi report date": "मंडी रिपोर्ट की तारीख",
    "Modal price (₹/quintal)": "मंडी भाव (₹/क्विंटल)",
    "No history was returned for this crop, market, and date range.": "इस फसल, मंडी और तारीख़ों के लिए भावों का इतिहास नहीं मिला।",
    "Latest mandi arrival date: {date}": "मंडी की नवीनतम आवक तारीख: {date}",
    "No current records were returned for this crop and state. The source may not have published a report yet.": "इस फसल और राज्य के लिए अभी रिकॉर्ड नहीं मिला। संभव है कि नई रिपोर्ट प्रकाशित न हुई हो।",
    "⭐ Highest guide in this view: {market}, {district} · ₹{price:,.0f}/quintal": "⭐ इस सूची का सबसे अधिक भाव-संकेत: {market}, {district} · ₹{price:,.0f}/क्विंटल",
    "Download latest mandi report (CSV)": "मंडी की नवीनतम रिपोर्ट डाउनलोड करें (CSV)",
    "Welcome": "स्वागत है",
    "Sign in": "साइन इन",
    "Create account": "खाता बनाएँ",
    "Username": "उपयोगकर्ता नाम",
    "Password": "पासवर्ड",
    "Choose a username": "उपयोगकर्ता नाम चुनें",
    "Create a password": "पासवर्ड बनाएँ",
    "Confirm password": "पासवर्ड की पुष्टि करें",
    "Sign in to compare mandi prices and explore practical farming insights.": "मंडी भावों की तुलना और खेती से जुड़ी उपयोगी जानकारी के लिए साइन इन करें।",
    "Your account stays on this device.": "आपका खाता इसी डिवाइस पर रहता है।",
    "We couldn't sign you in with those details.": "इन जानकारियों से साइन इन नहीं हो पाया।",
    "The passwords don't match.": "दोनों पासवर्ड मेल नहीं खाते।",
    "Choose a username between 3 and 40 characters.": "3 से 40 अक्षरों का उपयोगकर्ता नाम चुनें।",
    "Use only letters, numbers, periods, underscores, or hyphens in the username.": "उपयोगकर्ता नाम में केवल अक्षर, अंक, बिंदु, अंडरस्कोर या हाइफ़न इस्तेमाल करें।",
    "Use a password with at least 8 characters.": "कम से कम 8 अक्षरों का पासवर्ड इस्तेमाल करें।",
    "That username is already registered. Try signing in instead.": "यह उपयोगकर्ता नाम पहले से पंजीकृत है। साइन इन करने की कोशिश करें।",
    "No districts are available for this state in the bundled mandi dataset.": "इस राज्य के लिए मंडी डेटा में जिले उपलब्ध नहीं हैं।",
    "The bundled crop dataset is missing state or crop options, so a farm profile cannot be created.": "फसल डेटा में राज्य या फसल की जानकारी नहीं है, इसलिए खेती की प्रोफ़ाइल नहीं बन सकती।",
    "Weather unavailable": "मौसम की जानकारी उपलब्ध नहीं है",
    "No material rain or heat signal in the 3-day forecast": "तीन दिन के पूर्वानुमान में बारिश या गर्मी का कोई बड़ा संकेत नहीं है",
    "{rain} mm forecast rain over 3 days": "अगले 3 दिनों में {rain} मिमी बारिश का अनुमान",
    "highs up to {temperature}°C": "अधिकतम तापमान {temperature}°C तक",
    "Could not load the price data: {error}": "भाव डेटा लोड नहीं हो पाया: {error}",
    "This file does not contain enough usable crop and location data to build your farm profile.": "इस फ़ाइल में खेती की प्रोफ़ाइल के लिए पर्याप्त फसल और स्थान डेटा नहीं है।",
    "No usable crop names were found in this CSV.": "इस CSV में उपयोग योग्य फसल के नाम नहीं मिले।",
    "Market report state": "भाव रिपोर्ट का राज्य",
    "This crop is from your local dataset; it is not in the API's current commodity list. The price endpoint will still be queried for it.": "यह फसल स्थानीय डेटा में है, API की सूची में नहीं। फिर भी इसके भाव खोजे जाएँगे।",
    "The Mandi API did not return its supported state list.": "मंडी API से समर्थित राज्यों की सूची नहीं मिली।",
    "All mandis": "सभी मंडियाँ",
    "Price report state": "भाव रिपोर्ट का राज्य",
    "History date range": "इतिहास की तारीख़ सीमा",
    "Source: {source} · checked {time}": "स्रोत: {source} · जाँच का समय {time}",
    "Mandi report date": "मंडी रिपोर्ट की तारीख",
    "Mandi price history · {market}": "मंडी भावों का इतिहास · {market}",
    "State average aggregated by the API across reporting mandis.": "API ने रिपोर्ट करने वाली मंडियों का राज्य-औसत निकाला है।",
    "The selected mandi price service is temporarily unavailable: {error}": "चुनी गई मंडी भाव सेवा अभी उपलब्ध नहीं है: {error}",
    "Arrival date": "आवक की तारीख",
    "Good to see you, {user}": "वापसी पर स्वागत है, {user}",
    "Market prices vary; verify current prices with the selected mandi.": "मंडी भाव बदलते रहते हैं; चुनी हुई मंडी से वर्तमान भाव की पुष्टि करें।",
    "Dashboard view": "डैशबोर्ड दृश्य",
    "Market dashboard": "मंडी डैशबोर्ड",
    "Pesticide & fertilizer advisor": "कीटनाशक और उर्वरक सलाह",
    "Pesticide and fertilizer advisor": "कीटनाशक और उर्वरक सलाह",
    "Plan a safer crop-protection and fertilizer choice": "फसल सुरक्षा और उर्वरक का सुरक्षित विकल्प चुनें",
    "Crop protection choices from the MUP registered-use tables": "MUP पंजीकृत उपयोग तालिकाओं से फसल सुरक्षा विकल्प",
    "Choose a crop and product type. For pesticides, select the listed pest or disease. For fertilizer, select the grade from your soil test or crop plan.": "फसल और उत्पाद प्रकार चुनें। कीटनाशक के लिए सूची से कीट या रोग चुनें। उर्वरक के लिए मिट्टी परीक्षण या फसल योजना का ग्रेड चुनें।",
    "Select a fertilizer grade from your Soil Health Card, soil test, or local crop recommendation. The brand list does not calculate a crop dose.": "मृदा स्वास्थ्य कार्ड, मिट्टी परीक्षण या स्थानीय फसल सलाह से उर्वरक ग्रेड चुनें। ब्रांड सूची फसल की मात्रा की गणना नहीं करती।",
    "Pesticide group": "कीटनाशक समूह",
    "Source-linked pesticide and fertilizer guidance": "स्रोत सहित कीटनाशक और उर्वरक सलाह",
    "Pest or disease": "कीट या रोग",
    "Select a pest or disease": "कीट या रोग चुनें",
    "Other": "अन्य",
    "For Other, enter the pest or disease name": "अन्य चुनने पर कीट या रोग का नाम लिखें",
    "Example: fruit borer or powdery mildew": "उदाहरण: फल छेदक या चूर्णिल आसिता",
    "Registered composition matches": "पंजीकृत घटक से मेल",
    "Other MUP-registered composition options ({count})": "अन्य MUP-पंजीकृत घटक विकल्प ({count})",
    "Dataset pest name (optional)": "डेटासेट में कीट का नाम (वैकल्पिक)",
    "Type a name": "नाम लिखें",
    "This is an MUP registered-use match, not an efficacy ranking. The MUP confirms crop and target uses; it does not name commercial brands or compare their effectiveness.": "यह MUP में पंजीकृत उपयोग से मेल है, प्रभावशीलता की रैंकिंग नहीं। MUP फसल और लक्षित कीट/रोग के उपयोग की पुष्टि करता है; इसमें व्यावसायिक ब्रांड नाम या उनकी तुलना नहीं दी गई है।",
    "MUP registered composition": "MUP में पंजीकृत घटक",
    "MUP source": "MUP स्रोत",
    "Verified brand mapping": "जाँचा हुआ ब्रांड मिलान",
    "Company-listed crop and target": "कंपनी के अनुसार फसल और लक्षित कीट",
    "No verified brand mapping was found for this exact composition and crop issue.": "इस घटक और फसल समस्या के लिए जाँचा हुआ ब्रांड मिलान नहीं मिला।",
    "Company product claim": "कंपनी का उत्पाद दावा",
    "Brand information is a company claim, not independent comparative efficacy evidence. Confirm the current pack label before use.": "ब्रांड की जानकारी कंपनी का दावा है, स्वतंत्र तुलनात्मक प्रभावशीलता प्रमाण नहीं। उपयोग से पहले वर्तमान पैक लेबल की पुष्टि करें।",
    "No MUP match was found. Enter the pest or disease name as it appears on a crop advisory, or ask your local KVK to identify the issue.": "MUP में मेल नहीं मिला। कीट या रोग का नाम फसल सलाह में दिए अनुसार लिखें, या समस्या की पहचान के लिए स्थानीय कृषि विज्ञान केंद्र से पूछें।",
    "Other must include a pest or disease name before searching.": "खोज से पहले अन्य समस्या में कीट या रोग का नाम लिखें।",
    "MUP registered-use matches are shown below. Check the original pack label for the current dose, timing, safety directions, and harvest interval.": "MUP में पंजीकृत उपयोग के मेल नीचे दिए हैं। वर्तमान मात्रा, समय, सुरक्षा निर्देश और कटाई-पूर्व अंतराल के लिए मूल पैक लेबल देखें।",
    "No pesticide use is listed for this crop and group in the uploaded MUP tables.": "अपलोड की गई MUP तालिकाओं में इस फसल और समूह के लिए कीटनाशक उपयोग सूचीबद्ध नहीं है।",
    "MUP document dated 30 September 2026": "30 सितंबर 2026 की MUP दस्तावेज़ सूची",
    "Fungicide": "फफूंदनाशी",
    "Herbicide": "खरपतवारनाशी",
    "Bio-insecticide": "जैव कीटनाशक",
    "Bio-fungicide": "जैव फफूंदनाशी",
    "Get practical, source-linked crop guidance. Product and dose suggestions are shown only when current official evidence is available.": "स्रोत से जुड़ी उपयोगी फसल सलाह पाएँ। उत्पाद और मात्रा के सुझाव तभी दिखते हैं जब वर्तमान आधिकारिक साक्ष्य उपलब्ध हो।",
    "Crop": "फसल",
    "Product type": "उत्पाद का प्रकार",
    "Pesticide": "कीटनाशक",
    "Fertilizer": "उर्वरक",
    "Fertilizer grade / composition": "उर्वरक ग्रेड / संरचना",
    "Choose a fertilizer grade": "उर्वरक ग्रेड चुनें",
    "Brand product matches": "ब्रांड उत्पाद से मेल",
    "Product composition": "उत्पाद की संरचना",
    "Product type / application": "उत्पाद प्रकार / उपयोग",
    "Manufacturer product page": "निर्माता का उत्पाद पृष्ठ",
    "Market listing": "बाज़ार सूची",
    "Manufacturer-listed in India; local dealer stock is not checked. Confirm the product composition and availability with a licensed dealer.": "भारत में निर्माता की सूची में है; स्थानीय डीलर का स्टॉक जाँचा नहीं गया है। लाइसेंस प्राप्त डीलर से उत्पाद की संरचना और उपलब्धता की पुष्टि करें।",
    "This is a product-composition lookup, not a crop-specific dose. Use a grade only when it matches your soil test or local crop recommendation.": "यह उत्पाद की संरचना खोज है, फसल-विशिष्ट मात्रा नहीं। ग्रेड का उपयोग तभी करें जब वह मिट्टी परीक्षण या स्थानीय फसल सलाह से मेल खाता हो।",
    "No fertilizer brand is listed for this composition in the verified product catalog.": "जाँची हुई उत्पाद सूची में इस संरचना का कोई उर्वरक ब्रांड दर्ज नहीं है।",
    "Choose a fertilizer grade to see branded products with that composition.": "इस संरचना के ब्रांडेड उत्पाद देखने के लिए उर्वरक ग्रेड चुनें।",
    "Observed pest, disease, or nutrient issue": "दिखाई दिया कीट, रोग या पोषक समस्या",
    "For pest guidance, enter the pest or disease you have observed. For fertilizer guidance, the issue is optional.": "कीट सलाह के लिए दिखाई दिए कीट या रोग का नाम लिखें। उर्वरक सलाह के लिए समस्या लिखना वैकल्पिक है।",
    "Growth stage": "विकास अवस्था",
    "Farm area (acres)": "खेत का क्षेत्रफल (एकड़)",
    "Treatment preference": "उपचार की पसंद",
    "Current product in use": "अभी उपयोग हो रहा उत्पाद",
    "Season": "मौसम",
    "Soil type": "मिट्टी का प्रकार",
    "Kharif": "खरीफ",
    "Rabi": "रबी",
    "Zaid": "ज़ैद",
    "Other season": "अन्य मौसम",
    "Seedling": "अंकुर अवस्था",
    "Vegetative": "विकास अवस्था",
    "Flowering": "फूल आने की अवस्था",
    "Fruiting": "फल बनने की अवस्था",
    "Any verified option": "कोई भी जाँचा हुआ विकल्प",
    "Organic or biological": "जैविक या जैविक-नियंत्रण",
    "Chemical": "रासायनिक",
    "Maximum cost per acre (₹)": "अधिकतम लागत प्रति एकड़ (₹)",
    "Current treatment cost per acre (₹, optional)": "मौजूदा उपचार की लागत प्रति एकड़ (₹, वैकल्पिक)",
    "Find guidance": "सलाह देखें",
    "No verified chemical product catalog is configured. Source-linked crop guidance is available below; chemical brands, doses, and effectiveness rankings remain disabled.": "रासायनिक उत्पादों की जाँची हुई सूची उपलब्ध नहीं है। नीचे स्रोत सहित फसल सलाह दी गई है; रासायनिक ब्रांड, मात्रा और प्रभावशीलता क्रम अभी बंद हैं।",
    "No source-matched guidance was found for this crop and issue. Confirm the problem with your local KVK or agricultural expert before treatment.": "इस फसल और समस्या के लिए स्रोत से मेल खाती सलाह नहीं मिली। उपचार से पहले स्थानीय कृषि विज्ञान केंद्र या कृषि विशेषज्ञ से समस्या की पुष्टि करें।",
    "No pesticide or fertilizer brand, dose, or rate is recommended by this guide.": "यह मार्गदर्शिका कीटनाशक या उर्वरक का ब्रांड, मात्रा या दर नहीं बताती।",
    "Source-linked guidance": "स्रोत सहित सलाह",
    "Suggested field actions": "खेत में करने योग्य काम",
    "Official guidance": "आधिकारिक मार्गदर्शन",
    "General fertilizer guidance": "सामान्य उर्वरक सलाह",
    "Brinjal fruit and shoot borer guidance": "बैंगन के फल एवं तना छेदक की सलाह",
    "Tomato fruit borer guidance": "टमाटर के फल छेदक की सलाह",
    "Inspect brinjal plants regularly. Remove and safely destroy infested shoots and fruits, remove dry leaves, and keep the field clean. Maintain pheromone traps according to local KVK guidance. These steps are IPM actions, not a chemical treatment recommendation.": "बैंगन के पौधों की नियमित जाँच करें। प्रभावित टहनियों और फलों को हटाकर सुरक्षित रूप से नष्ट करें, सूखी पत्तियाँ हटाएँ और खेत साफ रखें। स्थानीय कृषि विज्ञान केंद्र की सलाह के अनुसार फेरोमोन ट्रैप का रखरखाव करें। ये समेकित कीट प्रबंधन के कदम हैं, रासायनिक उपचार की सलाह नहीं।",
    "For tomato fruit borer, use the non-chemical monitoring and biological-control practices described in the linked ICAR guidance, and confirm what is suitable for your location with a KVK. This guide does not specify trap counts or pesticide doses.": "टमाटर के फल छेदक के लिए जुड़े ICAR मार्गदर्शन में बताए गैर-रासायनिक निगरानी और जैविक नियंत्रण के तरीकों का उपयोग करें और स्थानीय कृषि विज्ञान केंद्र से अपने क्षेत्र के लिए उपयुक्तता की पुष्टि करें। यह मार्गदर्शिका ट्रैप की संख्या या कीटनाशक की मात्रा नहीं बताती।",
    "Use a current Soil Health Card or soil-test report to plan balanced nutrients for the crop and growth stage. Ask your local KVK or State Agricultural University for the applicable recommendation; soil texture alone cannot determine a safe fertilizer product or rate.": "फसल और विकास अवस्था के लिए संतुलित पोषक योजना बनाने हेतु वर्तमान मृदा स्वास्थ्य कार्ड या मिट्टी परीक्षण रिपोर्ट का उपयोग करें। लागू सिफारिश के लिए स्थानीय कृषि विज्ञान केंद्र या राज्य कृषि विश्वविद्यालय से पूछें; केवल मिट्टी की बनावट से सुरक्षित उर्वरक या दर तय नहीं की जा सकती।",
    "Open the current ICAR source and confirm local suitability before acting.": "कार्रवाई से पहले वर्तमान ICAR स्रोत देखें और स्थानीय उपयुक्तता की पुष्टि करें।",
    "This is practical guidance, not a diagnosis. If symptoms are uncertain or spreading, consult your local KVK before treatment.": "यह उपयोगी मार्गदर्शन है, निदान नहीं। लक्षण स्पष्ट न हों या फैल रहे हों तो उपचार से पहले स्थानीय कृषि विज्ञान केंद्र से सलाह लें।",
    "ICAR-IIVR, Selected Agricultural Technologies Compendium": "ICAR-IIVR, चयनित कृषि तकनीक संकलन",
    "ICAR-KVK North Goa, Soil-test-based balanced nutrient management": "ICAR-कृषि विज्ञान केंद्र उत्तर गोवा, मृदा परीक्षण आधारित संतुलित पोषण प्रबंधन",
    "The effectiveness model and verified catalog are not configured yet. No product ranking or effectiveness prediction is being claimed.": "प्रभावशीलता मॉडल और जाँची हुई सूची अभी उपलब्ध नहीं हैं। उत्पाद क्रम या प्रभावशीलता का कोई अनुमान दावा नहीं किया जा रहा है।",
    "The catalog template is included with the project. Product label matching and source checks run before any ranking.": "प्रोजेक्ट में सूची का नमूना दिया गया है। क्रम देने से पहले उत्पाद के लेबल और स्रोत की जाँच होती है।",
    "Verified catalog options": "जाँची हुई सूची के विकल्प",
    "No catalog option matches this crop, issue, preference, and budget. No recommendation was generated.": "इस फसल, समस्या, पसंद और बजट से मेल खाता कोई विकल्प नहीं है। कोई सुझाव नहीं बनाया गया।",
    "Best value": "सबसे उपयुक्त मूल्य",
    "Expected effectiveness": "अपेक्षित प्रभावशीलता",
    "Estimated cost per acre": "अनुमानित लागत प्रति एकड़",
    "Estimated total cost": "अनुमानित कुल लागत",
    "Compared with current treatment": "मौजूदा उपचार से तुलना",
    "Evidence source": "साक्ष्य स्रोत",
    "Label source": "लेबल स्रोत",
    "Catalog source date": "सूची की स्रोत तारीख",
    "Source date": "स्रोत की तारीख",
    "Catalog status": "सूची की स्थिति",
    "No verified catalog loaded": "कोई जाँची हुई सूची लोड नहीं है",
    "Verified products loaded: {count}": "जाँचे हुए उत्पाद लोड हुए: {count}",
    "This tool does not diagnose the problem or generate pesticide doses. Use only the current registered label for the selected crop and target. If symptoms are uncertain, consult a local KVK or agricultural expert before treatment.": "यह टूल समस्या का निदान नहीं करता और कीटनाशक की मात्रा नहीं बताता। चुनी गई फसल और लक्ष्य के लिए केवल वर्तमान पंजीकृत लेबल का पालन करें। लक्षण स्पष्ट न हों तो उपचार से पहले स्थानीय कृषि विज्ञान केंद्र या कृषि विशेषज्ञ से सलाह लें।",
    "Open CIB&RC registration information": "CIB&RC पंजीकरण जानकारी खोलें",
    "Open ICAR crop-protection guidance": "ICAR फसल-सुरक्षा मार्गदर्शन खोलें",
    "A verified product catalog is not available in this deployment.": "इस तैनाती में जाँची हुई उत्पाद सूची उपलब्ध नहीं है।",
    "Review the crop, target, label status, and evidence source before comparing eligible options.": "योग्य विकल्पों की तुलना से पहले फसल, लक्ष्य, लेबल स्थिति और साक्ष्य स्रोत जाँचें।",
    "Official label match, not a best-product prediction. Comparative efficacy and price data are not available.": "यह आधिकारिक लेबल से मेल है, सर्वोत्तम उत्पाद का अनुमान नहीं। तुलना योग्य प्रभावशीलता और कीमत का डेटा उपलब्ध नहीं है।",
    "Pest / disease or nutrient issue": "कीट / रोग या पोषक समस्या",
    "Other (describe)": "अन्य (विवरण दें)",
    "Describe the other issue": "दूसरी समस्या का विवरण दें",
    "For example, describe the pest or visible symptoms": "उदाहरण: कीट या दिखाई देने वाले लक्षण बताएँ",
    "General nutrient planning": "सामान्य पोषक योजना",
    "Fruit and shoot borer": "फल एवं तना छेदक",
    "Fruit borer": "फल छेदक",
    "Company": "कंपनी",
    "Brand": "ब्रांड",
    "Brand comparison and company claims": "ब्रांड तुलना और कंपनी के दावे",
    "Company claim": "कंपनी का दावा",
    "Research result for active ingredient": "सक्रिय घटक पर शोध परिणाम",
    "No comparable field-trial result": "तुलना योग्य खेत परीक्षण परिणाम उपलब्ध नहीं",
    "Company claims are marketing statements. Where shown, field results are from a trial of active-ingredient formulations, not these branded packs. Results are from one location and season and are not a guarantee.": "कंपनी के दावे प्रचार संबंधी जानकारी हैं। जहाँ दिखाए गए हैं, खेत परीक्षण के नतीजे सक्रिय घटक वाले उत्पादों के हैं, इन ब्रांड पैक के नहीं। परिणाम एक स्थान और मौसम के परीक्षण पर आधारित हैं, गारंटी नहीं।",
    "No verified multi-brand efficacy comparison is available for this crop and issue yet. No brand or efficacy ranking has been guessed.": "इस फसल और समस्या के लिए कई ब्रांडों की जाँची हुई तुलना अभी उपलब्ध नहीं है। कोई ब्रांड या प्रभावशीलता क्रम अनुमान से नहीं दिया गया है।",
    "This is a registered label match, not a best-product prediction. Brand-specific efficacy comparisons and local price comparisons are not available.": "यह पंजीकृत लेबल से मेल है, सर्वोत्तम उत्पाद का अनुमान नहीं। ब्रांड के अनुसार प्रभावशीलता और स्थानीय कीमतों की तुलना उपलब्ध नहीं है।",
    "Company-stated claim": "कंपनी का बताया दावा",
    "Active-ingredient trial": "सक्रिय घटक का खेत परीक्षण",
    "Registered label rate": "पंजीकृत लेबल दर",
    "Label spray water": "लेबल के अनुसार छिड़काव का पानी",
    "A brand-specific application rate is not reproduced here. Follow the current label on the original pack.": "यहाँ ब्रांड की उपयोग दर नहीं दी गई है। मूल पैक पर वर्तमान लेबल का पालन करें।",
    "Company product claim": "कंपनी का उत्पाद दावा",
    "Field study": "खेत अध्ययन",
    "Product label": "उत्पाद लेबल",
    "No comparable field-trial result for this crop and issue is in the reviewed dataset.": "जाँचे हुए डेटा में इस फसल और समस्या के लिए तुलना योग्य खेत परीक्षण परिणाम नहीं है।",
    "This comparison does not include local prices, and the field study did not test these brand names. It cannot identify a universal best-value brand. Check current registration and the original pack label, and ask a local KVK before spraying.": "इस तुलना में स्थानीय कीमतें शामिल नहीं हैं और खेत परीक्षण में इन ब्रांड नामों की जाँच नहीं हुई। इससे हर जगह के लिए सर्वोत्तम मूल्य वाला ब्रांड तय नहीं किया जा सकता। छिड़काव से पहले वर्तमान पंजीकरण और मूल पैक का लेबल जाँचें तथा स्थानीय कृषि विज्ञान केंद्र से सलाह लें।",
    "Company claims and label facts are not a brand comparison trial. The available brinjal field study did not test these brand names, and no local prices are included. This cannot identify a universal best-value brand. Check current registration and the original pack label, and ask a local KVK before spraying.": "कंपनी के दावे और लेबल की जानकारी ब्रांड तुलना का खेत परीक्षण नहीं हैं। बैंगन पर उपलब्ध खेत परीक्षण में इन ब्रांडों की जाँच नहीं हुई और स्थानीय कीमतें शामिल नहीं हैं। इससे हर जगह का सर्वोत्तम मूल्य वाला ब्रांड तय नहीं किया जा सकता। छिड़काव से पहले वर्तमान पंजीकरण और मूल पैक का लेबल जाँचें तथा स्थानीय कृषि विज्ञान केंद्र से सलाह लें।",
    "Active ingredient": "सक्रिय घटक",
    "days": "दिन",
    "hours": "घंटे",
    "Source checked": "स्रोत जाँचा गया",
    "Describe the issue before requesting guidance.": "सलाह लेने से पहले समस्या का विवरण दें।",
    "Official label match": "आधिकारिक लेबल से मेल",
    "Label application rate": "लेबल के अनुसार उपयोग दर",
    "Spray water volume": "छिड़काव के पानी की मात्रा",
    "Pre-harvest interval": "कटाई से पहले प्रतीक्षा अवधि",
    "Re-entry interval": "खेत में दोबारा प्रवेश का अंतराल",
    "Label crop stage": "लेबल में फसल की अवस्था",
    "Maximum applications": "अधिकतम छिड़काव",
    "Application interval": "छिड़काव का अंतराल",
    "Safety information from label": "लेबल की सुरक्षा जानकारी",
    "PPQS label source": "PPQS लेबल स्रोत",
    "Select a label-listed vegetative, flowering, or fruiting stage to view this rate.": "यह दर देखने के लिए लेबल में दी गई वानस्पतिक, फूल या फल अवस्था चुनें।",
    "No official label match was found for this crop and issue. Ask your local KVK to confirm an appropriate option.": "इस फसल और समस्या के लिए कोई आधिकारिक लेबल मेल नहीं मिला। उचित विकल्प की पुष्टि के लिए स्थानीय कृषि विज्ञान केंद्र से पूछें।",
    "Rate from the regional fertilizer source": "क्षेत्रीय उर्वरक स्रोत की दर",
    "N:P₂O₅:K₂O nutrient rate (kg/ha)": "N:P₂O₅:K₂O पोषक दर (किग्रा/हेक्टेयर)",
    "Farmyard manure": "गोबर की खाद",
    "Additional input": "अतिरिक्त इनपुट",
    "This is a regional nutrient schedule, not a fertilizer-bag rate. Adjust it using your current Soil Health Card and local KVK or university advice.": "यह क्षेत्रीय पोषक कार्यक्रम है, उर्वरक की बोरियों की दर नहीं। वर्तमान मृदा स्वास्थ्य कार्ड और स्थानीय कृषि विज्ञान केंद्र या विश्वविद्यालय की सलाह के अनुसार समायोजित करें।",
    "No crop, state, and season-matched fertilizer rate is in the verified dataset. Use a current soil test and local KVK or State Agricultural University recommendation; no rate has been guessed.": "जाँचे हुए डेटा में फसल, राज्य और मौसम से मेल खाती उर्वरक दर नहीं है। वर्तमान मिट्टी परीक्षण और स्थानीय कृषि विज्ञान केंद्र या राज्य कृषि विश्वविद्यालय की सलाह लें; कोई दर अनुमान से नहीं दी गई है।",
    "These are exact label details, not a comparative recommendation. Confirm the registration and all directions on the original product pack before purchase or use.": "ये लेबल के सटीक विवरण हैं, तुलना आधारित सिफारिश नहीं। खरीद या उपयोग से पहले मूल पैक पर पंजीकरण और सभी निर्देशों की पुष्टि करें।",
    "Market price trend": "मंडी भाव का रुझान",
    "Average reported modal price in ₹/quintal for the selected markets. This shows historical observations, not a forecast.": "चुनी हुई मंडियों का औसत रिपोर्ट किया गया भाव ₹/क्विंटल में। यह पुराने भाव दिखाता है, पूर्वानुमान नहीं।",
    "Historical chart appears when multiple reporting dates are available.": "कई रिपोर्ट तारीख़ें उपलब्ध होने पर ऐतिहासिक चार्ट दिखेगा।",
    "Each bar shows the reported price guide for a selected mandi. Hover or tap a bar to read its value.": "हर पट्टी चुनी हुई मंडी का रिपोर्ट किया गया भाव दिखाती है। भाव देखने के लिए पट्टी पर टैप करें।",
    "Mandi": "मंडी",
    "Price guide (₹ per quintal)": "भाव संकेत (₹ प्रति क्विंटल)",
    "Horizontal bar chart comparing reported mandi price guides for the selected crop.": "चुनी हुई फसल की रिपोर्ट की गई मंडी भाव तुलना का क्षैतिज चार्ट।",
    "Average modal price (₹/quintal)": "औसत मॉडल भाव (₹/क्विंटल)",
    "Line chart showing average reported mandi prices across the selected dates.": "चुनी हुई तारीख़ों के औसत रिपोर्ट किए गए मंडी भाव का रेखा चार्ट।",
    "Rainfed": "वर्षा आधारित", "Some irrigation": "कुछ सिंचाई", "Reliable irrigation": "नियमित सिंचाई",
    "Not sure": "पता नहीं", "Sandy": "रेतीली", "Loamy": "दोमट", "Clay": "चिकनी मिट्टी",
    "Black": "काली मिट्टी", "Alluvial": "जलोढ़ मिट्टी", "Red": "लाल मिट्टी", "Other": "अन्य",
}


def tr(text: str) -> str:
    """Translate a visible English label when Hindi is selected."""
    if st.session_state.get("ui_language") == "हिन्दी":
        return HINDI.get(text, text)
    return text


def render_language_picker(container=st, show_label: bool = False) -> None:
    container.selectbox(
        "🌐 Language / भाषा", ["English", "हिन्दी"], key="ui_language",
        label_visibility="visible" if show_label else "collapsed",
    )


def render_how_to_use_box() -> None:
    """Render the farmer guide inside the dashboard's How to use popover."""
    st.markdown(f"#### {tr('How to use this dashboard')}")
    st.markdown("1. " + tr("Choose your crop, then select the state, district, and variety you want to compare."))
    st.markdown("2. " + tr("Compare the reported mandi prices and the weather guide for your home district."))
    st.markdown("3. " + tr("Review the latest published mandi reports and the historical price chart."))
    st.markdown("4. " + tr("Use the download button to save the market comparison as a CSV file."))
    st.caption(tr("The weather guide is an illustrative planning aid, not an official mandi quote. Check the reported price and local conditions before making a sale decision."))


def display_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Translate common table headings while preserving the underlying data."""
    if st.session_state.get("ui_language") != "हिन्दी":
        return frame
    hindi_columns = {
        "State": "राज्य", "District": "जिला", "Market": "मंडी", "Commodity": "फसल",
        "Arrival Date": "आवक की तारीख", "Modal Price": "मंडी भाव",
        "Min Price": "न्यूनतम भाव", "Max Price": "अधिकतम भाव",
        "Reported price (₹/quintal)": "बताया गया भाव (₹/क्विंटल)",
        "Weather-adjusted guide (₹/quintal)": "मौसम आधारित संकेत (₹/क्विंटल)",
        "Weather guide (₹/quintal)": "मौसम आधारित संकेत (₹/क्विंटल)",
        "Previous modal price": "पिछला मंडी भाव", "Latest modal price": "नवीनतम मंडी भाव",
        "Change (₹/quintal)": "बदलाव (₹/क्विंटल)", "Change (%)": "बदलाव (%)",
        "Matched variety/grade rows": "मिलान की गई किस्म/ग्रेड प्रविष्टियाँ",
        "Variety": "किस्म", "Grade": "ग्रेड", "Market records": "मंडी रिकॉर्ड",
        "Data date": "डेटा की तारीख", "Price source": "भाव का स्रोत",
    }
    return frame.rename(columns=hindi_columns)


def market_price_bars(frame: pd.DataFrame, price_field: str, dark_mode: bool) -> str:
    """Build a compact, labelled SVG chart that remains readable on small screens."""
    rows = frame.head(25).copy()
    rows[price_field] = pd.to_numeric(rows[price_field], errors="coerce")
    rows = rows.dropna(subset=[price_field])
    maximum = max(float(rows[price_field].max()) if not rows.empty else 1.0, 1.0)
    row_height, chart_width, left, bar_width = 42, 1000, 285, 625
    height = max(120, 56 + len(rows) * row_height)
    background = "#18231d" if dark_mode else "#ffffff"
    text_color = "#e8f2eb" if dark_mode else "#263b31"
    grid_color = "#405247" if dark_mode else "#e2e9e3"
    track_color = "#2b3b30" if dark_mode else "#edf2ee"
    bars = []
    for index, (_, row) in enumerate(rows.iterrows()):
        y = 30 + index * row_height
        market = str(row.get("Market", ""))
        district = str(row.get("District", ""))
        state = str(row.get("State", ""))
        full_label = html_escape(f"{market}, {district}, {state}")
        display_market = html_escape(market if len(market) <= 30 else market[:27] + "…")
        value = max(0.0, float(row[price_field]))
        width = bar_width * value / maximum
        price_label = html_escape(f"₹{value:,.0f}")
        bars.append(
            f'<g><title>{full_label}: {price_label} per quintal</title>'
            f'<text x="12" y="{y + 17}" fill="{text_color}" font-size="15">{display_market}</text>'
            f'<rect x="{left}" y="{y}" width="{bar_width}" height="24" rx="7" fill="{track_color}"/>'
            f'<rect x="{left}" y="{y}" width="{width:.1f}" height="24" rx="7" fill="#40916c"/>'
            f'<text x="{left + bar_width + 14}" y="{y + 18}" fill="{text_color}" font-size="15" font-weight="600">{price_label}</text></g>'
        )
    grid = "".join(
        f'<line x1="{left + bar_width * fraction}" y1="20" x2="{left + bar_width * fraction}" y2="{height - 12}" stroke="{grid_color}" stroke-width="1"/>'
        for fraction in (0.25, 0.5, 0.75, 1.0)
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {chart_width} {height}" '
        f'role="img" aria-label="{html_escape(tr("Horizontal bar chart comparing reported mandi price guides for the selected crop."))}" '
        f'style="display:block;width:100%;height:auto;background:{background};border-radius:12px">'
        f'<g font-family="Arial, sans-serif">{grid}{"".join(bars)}</g></svg>'
    )


def historical_price_line(history: pd.DataFrame, dark_mode: bool) -> str:
    """Build an accessible SVG line chart for historical reported prices."""
    points = history.sort_values("Arrival_Date").dropna(subset=["Arrival_Date", "Modal Price"])
    values = [float(value) for value in points["Modal Price"]]
    dates = [pd.Timestamp(value) for value in points["Arrival_Date"]]
    width, height = 1000, 390
    left, right, top, bottom = 95, 36, 26, 66
    plot_width, plot_height = width - left - right, height - top - bottom
    low, high = min(values), max(values)
    if high == low:
        low, high = max(0, low - 100), high + 100
    else:
        padding = (high - low) * 0.15
        low, high = max(0, low - padding), high + padding
    dark = bool(dark_mode)
    background = "#18231d" if dark else "#ffffff"
    text_color = "#e8f2eb" if dark else "#263b31"
    grid_color = "#405247" if dark else "#e2e9e3"
    x_values = [left + plot_width * index / max(1, len(values) - 1) for index in range(len(values))]
    y_values = [top + plot_height * (high - value) / (high - low) for value in values]
    path = " ".join(("M" if index == 0 else "L") + f"{x:.1f},{y:.1f}" for index, (x, y) in enumerate(zip(x_values, y_values)))
    grid_lines = []
    for index in range(5):
        fraction = index / 4
        y = top + plot_height * fraction
        label_value = high - (high - low) * fraction
        grid_lines.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{grid_color}"/>'
            f'<text x="{left - 12}" y="{y + 5:.1f}" text-anchor="end" fill="{text_color}" font-size="14">₹{label_value:,.0f}</text>'
        )
    dots = []
    labels = []
    for x, y, date, value in zip(x_values, y_values, dates, values):
        date_label = date.strftime("%d %b %Y")
        price_label = f"₹{value:,.0f}"
        dots.append(
            f'<g><title>{html_escape(date_label)}: {html_escape(price_label)} per quintal</title>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#245c43" stroke="{background}" stroke-width="3"/></g>'
        )
        labels.append(
            f'<text x="{x:.1f}" y="{height - 28}" text-anchor="middle" fill="{text_color}" font-size="14">{html_escape(date.strftime("%d %b"))}</text>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{html_escape(tr("Line chart showing average reported mandi prices across the selected dates."))}" '
        f'style="display:block;width:100%;height:auto;background:{background};border-radius:12px">'
        f'<g font-family="Arial, sans-serif">{"".join(grid_lines)}'
        f'<path d="{path}" fill="none" stroke="#245c43" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
        f'{"".join(dots)}{"".join(labels)}</g></svg>'
    )


def get_database_url() -> str | None:
    """Read a shared database URL from the host environment or Streamlit secrets."""
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return database_url
    try:
        return st.secrets.get("DATABASE_URL")
    except (FileNotFoundError, RuntimeError):
        return None


def database_connection():
    """Connect to shared PostgreSQL when configured, otherwise use local SQLite."""
    database_url = get_database_url()
    if database_url:
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(database_url, row_factory=dict_row)
    connection = sqlite3.connect(USER_DB)
    connection.row_factory = sqlite3.Row
    return connection


def execute(connection, query: str, params: tuple = ()):
    """Use the placeholder style required by the configured database driver."""
    if get_database_url():
        query = query.replace("?", "%s")
    return connection.execute(query, params)

st.set_page_config(page_title="AgriSense", page_icon="🌾", layout="wide")


def apply_green_theme(dark: bool = False) -> None:
    """Apply the dashboard's light or dark color palette."""
    page_bg = "#000000" if dark else "#F2F8F3"
    card_bg = "#101010" if dark else "#FFFFFF"
    ink = "#F1F1F1" if dark else "#18352A"
    muted = "#B8B8B8" if dark else "#5C7165"
    sidebar_bg = "#080808" if dark else "#EAF3EC"
    border = "#303030" if dark else "#D7E6DA"
    st.markdown(
        """
        <style>
        :root {
            --forest: #1B4332;
            --leaf: #40916C;
            --leaf-deep: #245C43;
            --mint: #CFE3D6;
            --mist: @PAGE_BG;
            --gold: #E9C46A;
            --ink: @INK;
            --muted: @MUTED;
        }
        .stApp {
            background:
                radial-gradient(ellipse at 10% 0%, rgba(64, 145, 108, .12), transparent 35%),
                linear-gradient(135deg, @PAGE_BG 0%, @PAGE_BG 100%);
            color: var(--ink);
        }
        [data-testid="stHeader"] { background: @PAGE_BG; }
        .main .block-container { max-width: 1180px; padding-top: 2.4rem; padding-bottom: 3rem; }
        .agrisense-header-brand {
            position: fixed;
            top: .42rem;
            left: calc(18rem + max(0px, (100vw - 18rem - 1180px) / 2));
            z-index: 1000002;
            color: var(--ink);
            font-size: 1.05rem;
            font-weight: 750;
            line-height: 2.5rem;
            pointer-events: none;
        }
        .st-key-header_how_to_use {
            position: fixed !important;
            top: .28rem !important;
            right: 9rem !important;
            z-index: 1000002 !important;
            width: max-content !important;
        }
        @media (max-width: 760px) {
            .agrisense-header-brand { top: 2.8rem; left: 1rem; }
            .st-key-header_how_to_use { top: 2.75rem !important; right: 1rem !important; }
        }
        h1, h2, h3 { color: var(--ink); letter-spacing: -.025em; }
        p, label, [data-testid="stCaptionContainer"] { color: var(--muted); }
        section[data-testid="stSidebar"] { background: @SIDEBAR; border-right: 1px solid @BORDER; }
        section[data-testid="stSidebar"] h1, section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3 { color: var(--ink); }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: @CARD;
            border: 1px solid @BORDER;
            border-radius: 24px;
            box-shadow: 0 22px 60px rgba(27, 67, 50, .16);
        }
        div[data-testid="stTextInput"] input {
            border-radius: 11px;
            border-color: #C7D9CC;
            background: @CARD;
            color: var(--ink) !important;
        }
        div[data-testid="stTextInput"] input::placeholder { color: var(--muted); opacity: 1; }
        div[data-testid="stTextInput"] input:focus {
            border-color: var(--leaf);
            box-shadow: 0 0 0 2px rgba(64, 145, 108, .16);
        }
        .stButton button[kind="primaryFormSubmit"],
        .stButton button[kind="primary"], button[kind="primary"] {
            background: var(--forest);
            border: 1px solid var(--forest);
            border-radius: 11px;
            color: white;
            font-weight: 650;
            transition: background .15s ease, transform .15s ease, box-shadow .15s ease;
        }
        .stButton button[kind="primaryFormSubmit"]:hover,
        .stButton button[kind="primary"]:hover, button[kind="primary"]:hover {
            background: var(--leaf-deep);
            border-color: var(--leaf-deep);
            box-shadow: 0 7px 18px rgba(27, 67, 50, .18);
            transform: translateY(-1px);
        }
        div[data-testid="stTabs"] button[role="tab"] { color: var(--muted); }
        div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
            color: var(--ink);
            border-bottom-color: var(--leaf);
        }
        div[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background-color: var(--leaf); }
        div[data-testid="stMetric"] {
            background: @CARD;
            border: 1px solid @BORDER;
            border-radius: 16px;
            padding: 1rem 1.15rem;
        }
        div[data-testid="stMetricLabel"] p { color: var(--muted); }
        div[data-testid="stMetricValue"] { color: var(--ink); }
        [data-testid="stDataFrame"] { border: 1px solid #DDE9DF; border-radius: 12px; overflow: hidden; }
        [data-testid="stSelectbox"] label, [data-testid="stMultiSelect"] label { color: var(--ink); }
        .stMarkdown, [data-testid="stExpander"] { color: var(--ink); }
        .login-mark {
            width: 62px; height: 62px; margin: 0 auto 1rem; border-radius: 20px;
            display: grid; place-items: center; color: var(--forest); font-size: 31px;
            background: linear-gradient(145deg, #E5F2E8, #CFE3D6);
            border: 1px solid #C8DDCD;
        }
        .login-eyebrow {
            color: var(--leaf); font-size: .73rem; font-weight: 750;
            letter-spacing: .13em; text-align: center; margin: 0 0 .5rem;
        }
        .login-note {
            color: var(--muted); font-size: .88rem; text-align: center;
            line-height: 1.55; margin: -.3rem 0 1.2rem;
        }
        </style>
        """.replace("@PAGE_BG", page_bg).replace("@CARD", card_bg).replace("@INK", ink)
        .replace("@MUTED", muted).replace("@SIDEBAR", sidebar_bg).replace("@BORDER", border),
        unsafe_allow_html=True,
    )


def initialize_user_store() -> None:
    """Create account and farmer profile tables in the configured database."""
    shared_database = bool(get_database_url())
    binary_type = "BYTEA" if shared_database else "BLOB"
    timestamp_type = "TIMESTAMPTZ" if shared_database else "TEXT"
    with database_connection() as connection:
        execute(connection,
            """CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_salt {binary_type} NOT NULL,
                password_hash {binary_type} NOT NULL,
                created_at {timestamp_type} NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""".format(binary_type=binary_type, timestamp_type=timestamp_type)
        )
        execute(connection, "CREATE UNIQUE INDEX IF NOT EXISTS users_username_lower_idx ON users (LOWER(username))")
        execute(connection,
            """CREATE TABLE IF NOT EXISTS farmer_profiles (
                username TEXT PRIMARY KEY,
                state TEXT NOT NULL,
                district TEXT NOT NULL,
                crop TEXT NOT NULL,
                farm_size_acres REAL NOT NULL,
                irrigation TEXT NOT NULL,
                soil_type TEXT NOT NULL,
                updated_at {timestamp_type} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(username) REFERENCES users(username) ON DELETE CASCADE
            )""".format(timestamp_type=timestamp_type)
        )


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ROUNDS)


def create_account(username: str, password: str) -> tuple[bool, str]:
    username = username.strip()
    if len(username) < 3 or len(username) > 40:
        return False, "Choose a username between 3 and 40 characters."
    if not all(char.isalnum() or char in "._-" for char in username):
        return False, "Use only letters, numbers, periods, underscores, or hyphens in the username."
    if len(password) < 8:
        return False, "Use a password with at least 8 characters."

    salt = secrets.token_bytes(16)
    password_hash = hash_password(password, salt)
    try:
        with database_connection() as connection:
            execute(connection,
                "INSERT INTO users (username, password_salt, password_hash) VALUES (?, ?, ?)",
                (username, salt, password_hash),
            )
    except Exception as exc:
        if not isinstance(exc, sqlite3.IntegrityError) and getattr(exc, "sqlstate", None) != "23505":
            raise
        return False, "That username is already registered. Try signing in instead."
    return True, username


def authenticate(username: str, password: str) -> bool:
    with database_connection() as connection:
        row = execute(connection,
            "SELECT username, password_salt, password_hash FROM users WHERE LOWER(username) = LOWER(?)",
            (username.strip(),),
        ).fetchone()
    if row is None:
        return False
    stored_username, salt, stored_hash = row["username"], row["password_salt"], row["password_hash"]
    candidate_hash = hash_password(password, salt)
    if not hmac.compare_digest(candidate_hash, stored_hash):
        return False
    st.session_state["authenticated_user"] = stored_username
    return True


def get_farmer_profile(username: str) -> dict | None:
    with database_connection() as connection:
        row = execute(connection, "SELECT * FROM farmer_profiles WHERE LOWER(username) = LOWER(?)", (username,)).fetchone()
    return dict(row) if row else None


def save_farmer_profile(username: str, profile: dict) -> None:
    with database_connection() as connection:
        execute(connection,
            """INSERT INTO farmer_profiles
               (username, state, district, crop, farm_size_acres, irrigation, soil_type)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(username) DO UPDATE SET state=excluded.state, district=excluded.district,
               crop=excluded.crop, farm_size_acres=excluded.farm_size_acres,
               irrigation=excluded.irrigation, soil_type=excluded.soil_type,
               updated_at=CURRENT_TIMESTAMP""",
            (username, profile["state"], profile["district"], profile["crop"],
             profile["farm_size_acres"], profile["irrigation"], profile["soil_type"]),
        )


def render_farmer_setup(username: str, dataframe: pd.DataFrame, existing: dict | None = None) -> None:
    """Collect a small profile before opening the personalized dashboard."""
    st.title(tr("Let’s set up your farm profile"))
    st.write(tr("A few details help us start with the right crop, local mandi prices, and weather location."))
    states = sorted(dataframe["State"].dropna().unique())
    crops = sorted(dataframe["Commodity"].dropna().unique())
    if not states or not crops:
        st.error(tr("The bundled crop dataset is missing state or crop options, so a farm profile cannot be created."))
        return

    def reset_profile_district() -> None:
        selected_state = st.session_state.get("profile_state")
        state_districts = sorted(dataframe.loc[dataframe["State"] == selected_state, "District"].dropna().astype(str).unique())
        st.session_state["profile_district"] = state_districts[0] if state_districts else ""

    default_state = existing["state"] if existing and existing["state"] in states else states[0]
    if st.session_state.get("profile_state") not in states:
        st.session_state["profile_state"] = default_state
    state = st.selectbox(tr("Your state"), states, key="profile_state", on_change=reset_profile_district)
    districts = sorted(dataframe.loc[dataframe["State"] == state, "District"].dropna().astype(str).unique())
    if not districts:
        st.warning(tr("No districts are available for this state in the bundled mandi dataset."))
        return
    default_district = existing["district"] if existing and existing["district"] in districts else districts[0]
    if st.session_state.get("profile_district") not in districts:
        st.session_state["profile_district"] = default_district
    with st.container(border=True):
        col1, col2 = st.columns(2)
        district = col2.selectbox(tr("Your district"), districts, key="profile_district")
        crop_index = crops.index(existing["crop"]) if existing and existing["crop"] in crops else 0
        crop = col1.selectbox(tr("Main crop you want to track"), crops, index=crop_index, key="profile_crop")
        farm_size = col2.number_input(tr("Farm size (acres)"), min_value=0.1, max_value=100000.0,
                                      value=float(existing["farm_size_acres"]) if existing else 1.0, step=0.5)
        irrigation_options = ["Rainfed", "Some irrigation", "Reliable irrigation"]
        soil_options = ["Not sure", "Sandy", "Loamy", "Clay", "Black", "Alluvial", "Red", "Other"]
        irrigation_index = irrigation_options.index(existing["irrigation"]) if existing and existing["irrigation"] in irrigation_options else 0
        soil_index = soil_options.index(existing["soil_type"]) if existing and existing["soil_type"] in soil_options else 0
        irrigation = col1.selectbox(tr("Water access"), irrigation_options, index=irrigation_index, format_func=tr)
        soil_type = col2.selectbox(tr("Soil type (if known)"), soil_options, index=soil_index, format_func=tr)
        submitted = st.button(tr("Save profile and continue"), type="primary", use_container_width=True)
    if submitted:
        save_farmer_profile(username, {
            "state": state, "district": district, "crop": crop, "farm_size_acres": farm_size,
            "irrigation": irrigation, "soil_type": soil_type,
        })
        st.session_state.pop("editing_profile", None)
        st.rerun()
    st.caption(tr("Your profile is saved with your account. You can change it later from the sidebar."))


@st.cache_data
def load_data(file_bytes: bytes | None, default_path: str) -> pd.DataFrame:
    if file_bytes is not None:
        data = pd.read_csv(BytesIO(file_bytes))
    else:
        data = pd.read_csv(default_path)

    data = data.rename(
        columns={
            "Min_x0020_Price": "Min Price",
            "Max_x0020_Price": "Max Price",
            "Modal_x0020_Price": "Modal Price",
        }
    )
    required = {"State", "District", "Market", "Commodity", "Arrival_Date", "Modal Price"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")

    data["Arrival_Date"] = pd.to_datetime(data["Arrival_Date"], dayfirst=True, errors="coerce")
    for column in ("Min Price", "Max Price", "Modal Price"):
        if column in data.columns:
            data[column] = pd.to_numeric(data[column], errors="coerce")
    return data.dropna(subset=["Arrival_Date", "Modal Price", "Commodity", "Market"])


@st.cache_data(ttl=900, show_spinner=False)
def get_weather(place: str) -> tuple[dict, dict]:
    """Resolve a district and return current conditions plus a five-day forecast."""
    geo_query = urlencode({"name": place, "count": 1, "language": "en", "format": "json", "countryCode": "IN"})
    with urlopen(f"https://geocoding-api.open-meteo.com/v1/search?{geo_query}", timeout=12) as response:
        locations = json.loads(response.read().decode("utf-8")).get("results", [])
    if not locations:
        raise ValueError(f"Could not find coordinates for {place}.")
    location = locations[0]
    weather_query = urlencode({
        "latitude": location["latitude"], "longitude": location["longitude"],
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum",
        "forecast_days": 5, "timezone": "auto",
    })
    with urlopen(f"https://api.open-meteo.com/v1/forecast?{weather_query}", timeout=12) as response:
        forecast = json.loads(response.read().decode("utf-8"))
    return location, forecast


def _mandi_api_get(path: str, params: dict | None = None) -> dict:
    query = f"?{urlencode(params)}" if params else ""
    request = Request(f"https://mandi-api.onrender.com/v1/{path}{query}", headers={"User-Agent": "SmartFarmingDSS/1.0"})
    with urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not payload.get("success", False):
        raise ValueError(payload.get("message", f"Mandi API request failed: {path}"))
    return payload


@st.cache_data(ttl=21600, show_spinner=False)
def get_mandi_api_states() -> list[str]:
    return _mandi_api_get("states").get("data", [])


@st.cache_data(ttl=21600, show_spinner=False)
def get_mandi_api_commodities(state: str) -> list[str]:
    return _mandi_api_get("commodities", {"state": state}).get("data", [])


@st.cache_data(ttl=21600, show_spinner=False)
def get_mandi_api_markets(state: str) -> list[dict]:
    return _mandi_api_get("markets", {"state": state}).get("data", [])


def normalize_mandi_records(records: list[dict]) -> pd.DataFrame:
    prices = pd.DataFrame(records).rename(columns={
        "state": "State", "district": "District", "market": "Market",
        "commodity": "Commodity", "arrival_date": "Arrival Date",
        "min_price": "Min Price", "max_price": "Max Price", "modal_price": "Modal Price",
        "variety": "Variety", "grade": "Grade", "fetched_at": "Fetched At",
    })
    if not prices.empty:
        prices["Arrival Date"] = pd.to_datetime(prices["Arrival Date"], errors="coerce")
        if "Fetched At" in prices:
            prices["Fetched At"] = pd.to_datetime(prices["Fetched At"], errors="coerce")
        for column in ("Min Price", "Max Price", "Modal Price"):
            if column in prices:
                prices[column] = pd.to_numeric(prices[column], errors="coerce")
    return prices


@st.cache_data(ttl=300, show_spinner=False)
def get_mandi_api_prices(commodity: str, state: str, market: str | None = None,
                         variety: str | None = None, report_date: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Fetch current and recent mandi reports from the public mandi-api service."""
    params = {"state": state, "commodity": commodity}
    if market:
        params["market"] = market
    if variety:
        params["variety"] = variety
    if report_date:
        params["date"] = report_date
    payload = _mandi_api_get("prices", params)
    return normalize_mandi_records(payload.get("data", [])), payload.get("meta", {})


@st.cache_data(ttl=900, show_spinner=False)
def get_mandi_api_history(state: str, commodity: str, market: str | None,
                          from_date: str, to_date: str) -> tuple[pd.DataFrame, dict]:
    params = {"state": state, "commodity": commodity, "from": from_date, "to": to_date}
    if market:
        params["market"] = market
    payload = _mandi_api_get("prices/history", params)
    rows = payload.get("data", [])
    history = pd.DataFrame(rows).rename(columns={
        "arrival_date": "Arrival Date", "avg_modal_price": "Modal Price",
        "avg_min_price": "Min Price", "avg_max_price": "Max Price",
        "modal_price": "Modal Price", "min_price": "Min Price", "max_price": "Max Price",
        "data_points": "Market records",
    })
    if not history.empty:
        history["Arrival Date"] = pd.to_datetime(history["Arrival Date"], errors="coerce")
        for column in ("Modal Price", "Min Price", "Max Price", "Market records"):
            if column in history:
                history[column] = pd.to_numeric(history[column], errors="coerce")
    return history, payload.get("meta", {})


def weather_price_factor(data: dict) -> tuple[float, str]:
    """Return a small, explainable weather scenario factor (not a market forecast)."""
    daily = data.get("daily", {})
    rain = sum(float(value or 0) for value in daily.get("precipitation_sum", [])[:3])
    high_temps = [float(value) for value in daily.get("temperature_2m_max", [])[:3] if value is not None]
    adjustment = 0.03 if rain >= 20 else 0.015 if rain >= 5 else 0.0
    reasons = [tr("{rain} mm forecast rain over 3 days").format(rain=f"{rain:.0f}")] if adjustment else []
    if high_temps and max(high_temps) >= 38:
        adjustment += 0.01
        reasons.append(tr("highs up to {temperature}°C").format(temperature=f"{max(high_temps):.0f}"))
    return 1 + adjustment, "; ".join(reasons) if reasons else tr("No material rain or heat signal in the 3-day forecast")


def get_profile_weather(profile: dict) -> tuple[dict, dict] | None:
    try:
        location, data = get_weather(f"{profile['district']}, {profile['state']}, India")
        return location, data
    except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return None


@st.fragment(run_every=300)
def render_live_price_feed(commodity: str, commodity_options: list[str], profile: dict,
                           weather_factor: float = 1.0) -> None:
    """Refresh price reports every five minutes and use the API's own lookup/history endpoints."""
    st.subheader(tr("Latest published mandi prices"))
    st.caption(tr("Mandi API · checked every 5 minutes · prices change when new mandi reports are published."))
    if st.button(tr("Refresh now"), key="refresh_prices"):
        get_mandi_api_states.clear()
        get_mandi_api_commodities.clear()
        get_mandi_api_markets.clear()
        get_mandi_api_prices.clear()
        get_mandi_api_history.clear()
    try:
        api_states = get_mandi_api_states()
        if not api_states:
            st.warning(tr("The Mandi API did not return its supported state list."))
            return
        preferred_state = profile["state"] if profile["state"] in api_states else ("Maharashtra" if "Maharashtra" in api_states else api_states[0])
        live_state = st.selectbox(tr("Price report state"), api_states, index=api_states.index(preferred_state), key="live_api_state")

        api_commodities = get_mandi_api_commodities(live_state)
        commodity_choices = sorted(set(api_commodities) | set(commodity_options))
        preferred_crop = commodity if commodity in commodity_choices else (api_commodities[0] if api_commodities else commodity_choices[0])
        live_commodity = st.selectbox(tr("Crop / commodity"), commodity_choices,
                                      index=commodity_choices.index(preferred_crop), key="live_api_commodity")
        if live_commodity not in api_commodities:
            st.caption(tr("This crop is from your local dataset; it is not in the API's current commodity list. The price endpoint will still be queried for it."))

        market_rows = get_mandi_api_markets(live_state)
        district_names = sorted({str(row.get("district", "")).strip() for row in market_rows if row.get("district")})
        district_default = profile["district"] if profile["district"] in district_names else "All districts"
        district_options = ["All districts"] + district_names
        district_key = "live_api_district"
        if st.session_state.get(district_key) not in district_options:
            st.session_state[district_key] = district_default
        live_district = st.selectbox(tr("District"), district_options, format_func=tr, key=district_key)
        eligible_markets = [row for row in market_rows if live_district == "All districts" or str(row.get("district", "")).strip() == live_district]
        market_values = list(dict.fromkeys(str(row.get("market", "")) for row in eligible_markets if row.get("market")))
        market_labels = {str(row.get("market", "")): f"{str(row.get('market', '')).strip()} · {str(row.get('district', '')).strip()}" for row in eligible_markets if row.get("market")}
        market_options = [None] + market_values
        if st.session_state.get("live_api_market") not in market_options:
            st.session_state["live_api_market"] = None
        live_market = st.selectbox(tr("Mandi"), market_options, format_func=lambda value: tr("All mandis") if value is None else market_labels.get(value, value.strip()), key="live_api_market")

        initial_prices, _ = get_mandi_api_prices(live_commodity, live_state, market=live_market)
        if live_district != "All districts":
            initial_prices = initial_prices[initial_prices["District"].astype(str).str.strip() == live_district]
        varieties = sorted(initial_prices["Variety"].dropna().astype(str).unique()) if "Variety" in initial_prices else []
        variety_options = ["All varieties"] + varieties
        if st.session_state.get("live_api_variety") not in variety_options:
            st.session_state["live_api_variety"] = "All varieties"
        live_variety = st.selectbox(tr("Variety"), variety_options, format_func=tr, key="live_api_variety")
        date_values = sorted(initial_prices["Arrival Date"].dropna().dt.strftime("%Y-%m-%d").unique(), reverse=True) if not initial_prices.empty else []
        date_options = ["Latest available"] + date_values
        if st.session_state.get("live_api_date") not in date_options:
            st.session_state["live_api_date"] = "Latest available"
        live_date = st.selectbox(tr("Arrival date"), date_options, format_func=tr, key="live_api_date")
        selected_date = None if live_date == "Latest available" else live_date
        live_prices, meta = get_mandi_api_prices(
            live_commodity, live_state, market=live_market,
            variety=None if live_variety == "All varieties" else live_variety,
            report_date=selected_date,
        )
        if live_district != "All districts":
            live_prices = live_prices[live_prices["District"].astype(str).str.strip() == live_district]
        source_name = "mandi-api.onrender.com"

        st.markdown(f"#### {tr('Price history')}")
        if not initial_prices.empty:
            last_report = initial_prices["Arrival Date"].max().date()
            first_report = initial_prices["Arrival Date"].min().date()
        else:
            last_report = datetime.now().date()
            first_report = last_report - timedelta(days=30)
        range_start = max(first_report, last_report - timedelta(days=30))
        range_value = st.date_input(
            tr("History date range"), value=(range_start, last_report),
            key=f"live_history_range_{live_state}_{live_commodity}",
        )
        if isinstance(range_value, tuple) and len(range_value) == 2:
            from_date, to_date = range_value
            if from_date and to_date:
                history, history_meta = get_mandi_api_history(
                    live_state, live_commodity, live_market, from_date.isoformat(), to_date.isoformat()
                )
                if not history.empty:
                    history_title = tr("Mandi price history · {market}").format(
                        market=live_market.strip() if live_market else live_state + (" औसत" if st.session_state.get("ui_language") == "हिन्दी" else " average"))
                    history_chart = px.line(history, x="Arrival Date", y="Modal Price", markers=True,
                                            title=history_title, hover_data=[c for c in ("Min Price", "Max Price", "Market records") if c in history])
                    history_chart.update_layout(xaxis_title=tr("Mandi report date"), yaxis_title=tr("Modal price (₹/quintal)"),
                                                template="plotly_dark" if st.session_state.get("dark_mode") else "plotly_white")
                    st.plotly_chart(history_chart, use_container_width=True)
                    if history_meta.get("mode") == "STATE_AGGREGATE":
                        st.caption(tr("State average aggregated by the API across reporting mandis."))
                else:
                    st.info(tr("No history was returned for this crop, market, and date range."))
        checked = datetime.now().astimezone().strftime('%d %b %Y, %I:%M %p %Z')
        st.caption(tr("Source: {source} · checked {time}").format(source=source_name, time=checked))
        if live_prices.empty:
            st.info(tr("No current records were returned for this crop and state. The source may not have published a report yet."))
            return
        report_date = live_prices["Arrival Date"].max() if "Arrival Date" in live_prices else None
        latest = live_prices[live_prices["Arrival Date"] == report_date].copy() if pd.notna(report_date) else live_prices.copy()
        latest["Weather guide (₹/quintal)"] = latest["Modal Price"]
        home_district_rows = latest["District"].astype(str).str.strip().eq(profile["district"])
        if live_state == profile["state"]:
            latest.loc[home_district_rows, "Weather guide (₹/quintal)"] = (
                latest.loc[home_district_rows, "Modal Price"] * weather_factor
            ).round(0)
        if pd.notna(report_date):
            st.caption(tr("Latest mandi arrival date: {date}").format(date=f"{report_date:%d %b %Y}"))
        if "Modal Price" in latest and not latest.empty:
            best = latest.loc[latest["Weather guide (₹/quintal)"].idxmax()]
            message = tr("⭐ Highest guide in this view: {market}, {district} · ₹{price:,.0f}/quintal")
            st.success(message.format(market=best.get('Market', 'Market'), district=best.get('District', ''),
                                      price=best['Weather guide (₹/quintal)']))
        st.dataframe(display_columns(latest), use_container_width=True, hide_index=True)
        st.download_button(
            tr("Download latest mandi report (CSV)"), latest.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{commodity.lower().replace(' ', '-')}-latest-mandi-prices.csv",
            mime="text/csv", key="download_live_prices",
        )
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        st.warning(tr("The selected mandi price service is temporarily unavailable: {error}").format(error=exc))


def get_current_dashboard_prices(commodity: str, selected_states: list[str], selected_districts: list[str],
                                 selected_varieties: list[str] | None, historical: pd.DataFrame) -> pd.DataFrame:
    """Use each mandi's latest API report, with clearly marked archived fallback rows."""
    api_states: set[str] = set()
    try:
        api_states = set(get_mandi_api_states())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, ValueError):
        pass

    snapshots = []
    for state in selected_states:
        current = pd.DataFrame()
        if state in api_states:
            try:
                current, _ = get_mandi_api_prices(commodity, state)
            except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, ValueError):
                current = pd.DataFrame()
        if not current.empty:
            current = current[current["State"].astype(str).str.strip().eq(state)]
            if selected_districts:
                district_names = {str(name).strip() for name in selected_districts}
                current = current[current["District"].astype(str).str.strip().isin(district_names)]
            else:
                current = current.iloc[0:0]
            if selected_varieties is not None:
                if "Variety" in current:
                    current = current[current["Variety"].astype(str).isin(selected_varieties)]
                else:
                    current = current.iloc[0:0]
            if not current.empty:
                keys = ["State", "District", "Market"]
                keys.extend(name for name in ("Variety", "Grade") if name in current.columns)
                latest_dates = current.groupby(keys, dropna=False)["Arrival Date"].transform("max")
                current = current[current["Arrival Date"].eq(latest_dates)].copy()
                current = current.rename(columns={"Arrival Date": "Arrival_Date"})
                current["Price source"] = "Mandi API"
                snapshots.append(current)
                continue

        archived = historical[historical["State"].astype(str).str.strip().eq(state)].copy()
        if not archived.empty:
            archive_date = archived["Arrival_Date"].max()
            archived = archived[archived["Arrival_Date"].eq(archive_date)].copy()
            archived["Price source"] = "Bundled snapshot"
            snapshots.append(archived)

    if snapshots:
        return pd.concat(snapshots, ignore_index=True, sort=False)
    return historical.iloc[0:0].assign(**{"Price source": pd.Series(dtype=str)})


def get_dashboard_price_history(commodity: str, selected_states: list[str], from_date: str,
                                to_date: str) -> pd.DataFrame:
    """Load the API's published state-average modal prices for the selected month."""
    try:
        supported_states = set(get_mandi_api_states())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, ValueError):
        return pd.DataFrame()
    histories = []
    for state in selected_states:
        if state not in supported_states:
            continue
        try:
            history, _ = get_mandi_api_history(state, commodity, None, from_date, to_date)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, ValueError):
            continue
        if history.empty:
            continue
        history = history.copy()
        history["State"] = state
        histories.append(history)
    if not histories:
        return pd.DataFrame()
    result = pd.concat(histories, ignore_index=True, sort=False)
    result = result.dropna(subset=["Arrival Date", "Modal Price"])
    return result.sort_values(["Arrival Date", "State"])


def build_daily_price_changes(current: pd.DataFrame, previous: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp | None]:
    """Compare like-for-like mandi, variety, and grade price reports across two dates."""
    if current.empty or previous.empty:
        return pd.DataFrame(), None
    current_date = current["Arrival_Date"].max()
    previous_date = previous[previous["Arrival_Date"] < current_date]["Arrival_Date"].max()
    if pd.isna(previous_date):
        return pd.DataFrame(), None
    current_rows = current[current["Arrival_Date"] == current_date]
    previous_rows = previous[previous["Arrival_Date"] == previous_date]
    match_keys = ["State", "District", "Market", "Commodity"]
    match_keys.extend(name for name in ("Variety", "Grade") if name in current_rows and name in previous_rows)
    latest = current_rows.groupby(match_keys, dropna=False, as_index=False)["Modal Price"].mean()
    prior = previous_rows.groupby(match_keys, dropna=False, as_index=False)["Modal Price"].mean()
    matched = latest.merge(prior, on=match_keys, suffixes=("_latest", "_previous"))
    if matched.empty:
        return pd.DataFrame(), previous_date
    matched["Change (₹/quintal)"] = matched["Modal Price_latest"] - matched["Modal Price_previous"]
    market_changes = matched.groupby(["State", "District", "Market"], as_index=False).agg(
        **{
            "Previous modal price": ("Modal Price_previous", "mean"),
            "Latest modal price": ("Modal Price_latest", "mean"),
            "Change (₹/quintal)": ("Change (₹/quintal)", "mean"),
            "Matched variety/grade rows": ("Change (₹/quintal)", "size"),
        }
    )
    market_changes["Change (%)"] = (
        market_changes["Change (₹/quintal)"] / market_changes["Previous modal price"].replace(0, pd.NA) * 100
    )
    return market_changes.sort_values("Change (₹/quintal)", ascending=False), previous_date


def render_login_page() -> None:
    lang_left, lang_right = st.columns([5, 1])
    with lang_right:
        render_language_picker()
    left, center, right = st.columns([1, 1.8, 1], vertical_alignment="center")
    with center:
        with st.container(border=True, key="login_card"):
            st.markdown('<div class="login-mark">🌾</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="login-eyebrow">{tr("AGRISENSE · SMART FARMING")}</div>', unsafe_allow_html=True)
            st.title(tr("Welcome"))
            st.markdown(
                f'<div class="login-note">{tr("Sign in to compare mandi prices and explore practical farming insights.")}</div>',
                unsafe_allow_html=True,
            )

            sign_in, register = st.tabs([tr("Sign in"), tr("Create account")])
            with sign_in:
                with st.form("sign_in_form"):
                    username = st.text_input(tr("Username"), key="sign_in_username")
                    password = st.text_input(tr("Password"), type="password", key="sign_in_password")
                    submitted = st.form_submit_button(tr("Sign in"), type="primary", use_container_width=True)
                if submitted:
                    if authenticate(username, password):
                        st.rerun()
                    st.error(tr("We couldn't sign you in with those details."))

            with register:
                with st.form("register_form"):
                    new_username = st.text_input(tr("Choose a username"), key="register_username")
                    new_password = st.text_input(tr("Create a password"), type="password", key="register_password")
                    confirm_password = st.text_input(tr("Confirm password"), type="password", key="register_confirm")
                    submitted = st.form_submit_button(tr("Create account"), type="primary", use_container_width=True)
                if submitted:
                    if new_password != confirm_password:
                        st.error(tr("The passwords don't match."))
                    else:
                        created, message = create_account(new_username, new_password)
                        if created:
                            st.session_state["authenticated_user"] = message
                            st.rerun()
                        st.error(tr(message))
            st.markdown(
                f'<div class="login-note" style="font-size:.76rem;margin:.9rem 0 0">{tr("Your account stays on this device.")}</div>',
                unsafe_allow_html=True,
            )


PROTECTION_CATALOG_COLUMNS = {
    "product_name", "company", "brand_name", "crop", "target_issue", "active_ingredient",
    "label_verified", "label_rate", "water_volume", "crop_stage", "pre_harvest_days",
    "re_entry_hours", "max_applications", "application_interval", "safety_note",
    "label_url", "source_name", "source_checked_on",
}
BRAND_COMPARISON_COLUMNS = {
    "crop", "target_issue", "brand_name", "company", "active_ingredient", "company_claim",
    "company_claim_url", "label_rate", "label_water_volume", "label_url", "trial_treatment",
    "trial_fruit_damage_pct", "trial_yield_t_ha", "trial_bc_ratio", "trial_location",
    "trial_season", "trial_source_url", "source_checked_on",
}
FERTILIZER_RATE_COLUMNS = {
    "crop", "state", "season", "n_kg_ha", "p2o5_kg_ha", "k2o_kg_ha", "fym_rate",
    "other_input", "source_note", "source_label", "source_url", "source_year",
}
FERTILIZER_PRODUCT_COLUMNS = {
    "grade_label", "product_name", "brand_name", "company", "composition", "application_type",
    "manufacturer_url", "market_listing_url", "source_checked_on",
}


def is_official_source_url(value: str, allowed_domains: tuple[str, ...]) -> bool:
    """Accept HTTPS source links only from explicitly allowed domains."""
    parsed = urlparse(str(value).strip())
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(host == domain or host.endswith(f".{domain}") for domain in allowed_domains)


def load_advisory_guidance() -> pd.DataFrame:
    """Load concise guidance only when its source is on the official ICAR domain."""
    columns = ["product_type", "crop", "target_issue", "title", "action", "source_label", "source_url", "source_date"]
    if not ADVISORY_GUIDANCE.exists():
        return pd.DataFrame(columns=columns)
    try:
        guidance = pd.read_csv(ADVISORY_GUIDANCE, dtype=str).fillna("")
    except (OSError, pd.errors.ParserError, UnicodeDecodeError):
        return pd.DataFrame(columns=columns)
    if not set(columns).issubset(guidance.columns):
        return pd.DataFrame(columns=columns)
    valid_source = guidance["source_url"].map(lambda url: is_official_source_url(url, ("icar.gov.in",)))
    complete = guidance[["product_type", "crop", "title", "action", "source_label", "source_date"]].apply(
        lambda column: column.astype(str).str.strip().ne("")
    ).all(axis=1)
    return guidance[valid_source & complete].copy()


def find_advisory_guidance(guidance: pd.DataFrame, product_type: str, crop: str, target_issue: str) -> pd.Series | None:
    """Return a source-validated exact crop/issue match or the general fertilizer rule."""
    if guidance.empty:
        return None
    normalized_type = product_type.strip().casefold()
    normalized_crop = crop.strip().casefold()
    normalized_issue = " ".join(target_issue.strip().casefold().replace("-", " ").split())
    if normalized_type == "fertilizer":
        matches = guidance[
            guidance["product_type"].str.strip().str.casefold().eq("fertilizer")
            & guidance["crop"].str.strip().str.casefold().eq("all crops")
        ]
        return matches.iloc[0] if not matches.empty else None

    aliases = {
        ("brinjal", "fruit and shoot borer"): {"fruit and shoot borer", "shoot and fruit borer", "brinjal fruit and shoot borer", "brinjal shoot and fruit borer", "leucinodes orbonalis"},
        ("tomato", "fruit borer"): {"fruit borer", "tomato fruit borer", "helicoverpa armigera"},
    }
    for (known_crop, known_issue), issue_names in aliases.items():
        if normalized_crop == known_crop and normalized_issue in issue_names:
            matches = guidance[
                guidance["product_type"].str.strip().str.casefold().eq("pesticide")
                & guidance["crop"].str.strip().str.casefold().eq(known_crop)
                & guidance["target_issue"].str.strip().str.casefold().eq(known_issue)
            ]
            return matches.iloc[0] if not matches.empty else None
    return None


def load_protection_catalog() -> tuple[pd.DataFrame, str | None]:
    """Read pesticide rates from official PPQS label records; never infer efficacy."""
    if not PROTECTION_CATALOG.exists():
        return pd.DataFrame(columns=sorted(PROTECTION_CATALOG_COLUMNS)), None
    try:
        catalog = pd.read_csv(PROTECTION_CATALOG, dtype=str).fillna("")
    except (OSError, pd.errors.ParserError, UnicodeDecodeError):
        return pd.DataFrame(columns=sorted(PROTECTION_CATALOG_COLUMNS)), tr("A verified product catalog is not available in this deployment.")
    if not PROTECTION_CATALOG_COLUMNS.issubset(catalog.columns):
        return pd.DataFrame(columns=sorted(PROTECTION_CATALOG_COLUMNS)), tr("A verified product catalog is not available in this deployment.")

    truthy = {"1", "true", "yes", "approved", "verified"}
    catalog["label_verified"] = catalog["label_verified"].str.strip().str.casefold().isin(truthy)
    for field in ("pre_harvest_days", "re_entry_hours", "max_applications"):
        catalog[field] = pd.to_numeric(catalog[field], errors="coerce")
    label_ok = catalog["label_url"].map(lambda url: is_official_source_url(url, ("ppqs.gov.in",)))
    required_text = (
        "product_name", "company", "crop", "target_issue", "active_ingredient", "label_rate",
        "water_volume", "crop_stage", "application_interval", "safety_note", "source_name", "source_checked_on",
    )
    text_complete = catalog[list(required_text)].apply(
        lambda column: column.astype(str).str.strip().ne("")
    ).all(axis=1)
    numeric_complete = catalog[["pre_harvest_days", "re_entry_hours", "max_applications"]].notna().all(axis=1)
    catalog = catalog[catalog["label_verified"] & label_ok & text_complete & numeric_complete].copy()
    return catalog, None


def find_label_matches(catalog: pd.DataFrame, crop: str, target_issue: str, growth_stage: str) -> pd.DataFrame:
    """Return exact crop/target matches only when the entered growth stage fits the label."""
    if catalog.empty or not target_issue.strip():
        return catalog.iloc[0:0].copy()
    normalized_issue = " ".join(target_issue.strip().casefold().replace("-", " ").split())
    aliases = {
        ("brinjal", "fruit and shoot borer"): {"fruit and shoot borer", "shoot and fruit borer", "brinjal fruit and shoot borer", "brinjal shoot and fruit borer", "leucinodes orbonalis"},
        ("tomato", "fruit borer"): {"fruit borer", "tomato fruit borer", "helicoverpa armigera"},
    }
    canonical_issue = next(
        (issue for (known_crop, issue), names in aliases.items()
         if crop.strip().casefold() == known_crop and normalized_issue in names),
        normalized_issue,
    )
    eligible = catalog[
        catalog["crop"].str.strip().str.casefold().eq(crop.strip().casefold())
        & catalog["target_issue"].str.strip().str.casefold().eq(canonical_issue)
    ].copy()
    label_stages = eligible["crop_stage"].str.strip().str.casefold()
    stage = growth_stage.strip().casefold()
    allowed_stages = {"vegetative", "flowering", "fruiting", "not sure"}
    stage_matches = label_stages.str.contains("all stages", na=False) | (
        label_stages.str.contains("vegetative to reproductive", na=False) & (stage in allowed_stages)
    )
    return eligible[stage_matches].copy()


def load_brand_comparisons() -> pd.DataFrame:
    """Load crop/issue brand facts with separate company, label, and research sources."""
    if not BRAND_COMPARISON_CATALOG.exists():
        return pd.DataFrame(columns=sorted(BRAND_COMPARISON_COLUMNS))
    try:
        comparisons = pd.read_csv(BRAND_COMPARISON_CATALOG, dtype=str).fillna("")
    except (OSError, pd.errors.ParserError, UnicodeDecodeError):
        return pd.DataFrame(columns=sorted(BRAND_COMPARISON_COLUMNS))
    if not BRAND_COMPARISON_COLUMNS.issubset(comparisons.columns):
        return pd.DataFrame(columns=sorted(BRAND_COMPARISON_COLUMNS))

    for field in ("trial_fruit_damage_pct", "trial_yield_t_ha", "trial_bc_ratio"):
        comparisons[field] = pd.to_numeric(comparisons[field], errors="coerce")
    company_domains = ("ag.fmc.com", "crystalcropprotection.com", "cropscience.bayer.in")
    company_ok = comparisons["company_claim_url"].map(lambda url: is_official_source_url(url, company_domains))
    label_ok = comparisons["label_url"].eq("") | comparisons["label_url"].map(
        lambda url: is_official_source_url(url, ("ppqs.gov.in", "ag.fmc.com", "cropscience.bayer.in"))
    )
    trial_ok = comparisons["trial_source_url"].eq("") | comparisons["trial_source_url"].map(
        lambda url: is_official_source_url(url, ("ijcmas.com",))
    )
    required_text = [
        "crop", "target_issue", "brand_name", "company", "active_ingredient", "company_claim",
        "source_checked_on",
    ]
    complete = comparisons[required_text].apply(lambda column: column.astype(str).str.strip().ne("")).all(axis=1)
    trial_fields = ["trial_fruit_damage_pct", "trial_yield_t_ha", "trial_bc_ratio"]
    trial_complete = comparisons[trial_fields].notna().all(axis=1)
    trial_absent = comparisons[trial_fields].isna().all(axis=1) & comparisons["trial_source_url"].eq("")
    return comparisons[company_ok & label_ok & trial_ok & complete & (trial_complete | trial_absent)].copy()


def find_brand_comparisons(comparisons: pd.DataFrame, crop: str, target_issue: str) -> pd.DataFrame:
    """Return official company/label facts for an exact crop and issue pair."""
    if comparisons.empty or not target_issue.strip():
        return comparisons.iloc[0:0].copy()
    normalized_issue = " ".join(target_issue.strip().casefold().replace("-", " ").split())
    aliases = {
        ("brinjal", "fruit and shoot borer"): {
            "fruit and shoot borer", "shoot and fruit borer", "brinjal fruit and shoot borer",
            "brinjal shoot and fruit borer", "leucinodes orbonalis",
        },
    }
    canonical_issue = next(
        (issue for (known_crop, issue), names in aliases.items()
         if crop.strip().casefold() == known_crop and normalized_issue in names),
        normalized_issue,
    )
    return comparisons[
        comparisons["crop"].str.strip().str.casefold().eq(crop.strip().casefold())
        & comparisons["target_issue"].str.strip().str.casefold().eq(canonical_issue)
    ].copy()


def render_brand_comparison(crop: str, target_issue: str) -> None:
    """Show company claims alongside, but distinct from, active-ingredient field results."""
    st.subheader(tr("Brand comparison and company claims"))
    comparisons = find_brand_comparisons(load_brand_comparisons(), crop, target_issue)
    if comparisons.empty:
        st.info(tr("No verified multi-brand efficacy comparison is available for this crop and issue yet. No brand or efficacy ranking has been guessed."))
        return

    st.caption(tr("Company claims are marketing statements. Where shown, field results are from a trial of active-ingredient formulations, not these branded packs. Results are from one location and season and are not a guarantee."))
    summary_rows = []
    for _, item in comparisons.iterrows():
        if pd.notna(item["trial_fruit_damage_pct"]):
            result = (
                f"{item['trial_fruit_damage_pct']:g}% fruit damage; "
                f"{item['trial_yield_t_ha']:g} t/ha; B:C {item['trial_bc_ratio']:g}"
            )
        else:
            result = tr("No comparable field-trial result")
        summary_rows.append({
            tr("Brand"): f"{item['brand_name']} ({item['company']})",
            tr("Company claim"): item["company_claim"],
            tr("Research result for active ingredient"): result,
        })
    st.table(pd.DataFrame(summary_rows))
    for _, item in comparisons.iterrows():
        with st.container(border=True):
            st.markdown(f"### {item['brand_name']} · {item['company']}")
            st.write(f"**{tr('Active ingredient')}:** {item['active_ingredient']}")
            st.write(f"**{tr('Company-stated claim')}:** {item['company_claim']}")
            if pd.notna(item["trial_fruit_damage_pct"]):
                st.caption(
                    f"{tr('Active-ingredient trial')}: {item['trial_treatment']} · "
                    f"{item['trial_location']}, {item['trial_season']}"
                )
            else:
                st.caption(tr("No comparable field-trial result for this crop and issue is in the reviewed dataset."))
            if item["label_rate"].strip():
                st.write(f"**{tr('Registered label rate')}:** {item['label_rate']}")
                if item["label_water_volume"].strip():
                    st.write(f"**{tr('Label spray water')}:** {item['label_water_volume']}")
            else:
                st.caption(tr("A brand-specific application rate is not reproduced here. Follow the current label on the original pack."))
            link_cols = st.columns(3)
            link_cols[0].link_button(tr("Company product claim"), item["company_claim_url"], use_container_width=True)
            if item["trial_source_url"].strip():
                link_cols[1].link_button(tr("Field study"), item["trial_source_url"], use_container_width=True)
            if item["label_url"].strip():
                link_cols[2].link_button(tr("Product label"), item["label_url"], use_container_width=True)
    st.warning(tr("Company claims and label facts are not a brand comparison trial. The available brinjal field study did not test these brand names, and no local prices are included. This cannot identify a universal best-value brand. Check current registration and the original pack label, and ask a local KVK before spraying."))


def load_fertilizer_rates() -> pd.DataFrame:
    """Load regional nutrient rates only when linked to an official ICAR source."""
    path = ROOT / "crop_fertilizer_rates.csv"
    if not path.exists():
        return pd.DataFrame(columns=sorted(FERTILIZER_RATE_COLUMNS))
    try:
        rates = pd.read_csv(path, dtype=str).fillna("")
    except (OSError, pd.errors.ParserError, UnicodeDecodeError):
        return pd.DataFrame(columns=sorted(FERTILIZER_RATE_COLUMNS))
    if not FERTILIZER_RATE_COLUMNS.issubset(rates.columns):
        return pd.DataFrame(columns=sorted(FERTILIZER_RATE_COLUMNS))
    source_ok = rates["source_url"].map(lambda url: is_official_source_url(url, ("icar.gov.in",)))
    required_text = ["crop", "state", "season", "fym_rate", "other_input", "source_note", "source_label", "source_year"]
    complete = rates[required_text].apply(lambda column: column.astype(str).str.strip().ne("")).all(axis=1)
    for field in ("n_kg_ha", "p2o5_kg_ha", "k2o_kg_ha"):
        rates[field] = pd.to_numeric(rates[field], errors="coerce")
    numeric_ok = rates[["n_kg_ha", "p2o5_kg_ha", "k2o_kg_ha"]].notna().all(axis=1)
    return rates[source_ok & complete & numeric_ok].copy()


def find_fertilizer_rate(rates: pd.DataFrame, crop: str, state: str, season: str) -> pd.Series | None:
    if rates.empty:
        return None
    matches = rates[
        rates["crop"].str.strip().str.casefold().eq(crop.strip().casefold())
        & rates["state"].str.strip().str.casefold().eq(state.strip().casefold())
        & rates["season"].str.strip().str.casefold().eq(season.strip().casefold())
    ]
    return matches.iloc[0] if not matches.empty else None


def load_fertilizer_product_catalog() -> pd.DataFrame:
    """Load branded fertilizer products only from official manufacturer sources."""
    if not FERTILIZER_PRODUCT_CATALOG.exists():
        return pd.DataFrame(columns=sorted(FERTILIZER_PRODUCT_COLUMNS))
    try:
        products = pd.read_csv(FERTILIZER_PRODUCT_CATALOG, dtype=str).fillna("")
    except (OSError, pd.errors.ParserError, UnicodeDecodeError):
        return pd.DataFrame(columns=sorted(FERTILIZER_PRODUCT_COLUMNS))
    if not FERTILIZER_PRODUCT_COLUMNS.issubset(products.columns):
        return pd.DataFrame(columns=sorted(FERTILIZER_PRODUCT_COLUMNS))
    required = [
        "grade_label", "product_name", "brand_name", "company", "composition", "application_type",
        "manufacturer_url", "source_checked_on",
    ]
    complete = products[required].apply(lambda column: column.astype(str).str.strip().ne("")).all(axis=1)
    manufacturer_domains = ("iffco.in", "kribhco.net", "coromandel.biz", "paradeepphosphates.com")
    manufacturer_ok = products["manufacturer_url"].map(lambda url: is_official_source_url(url, manufacturer_domains))
    listing_ok = products["market_listing_url"].str.strip().eq("") | products["market_listing_url"].map(
        lambda url: is_official_source_url(url, ("iffcobazar.co.in",))
    )
    return products[complete & manufacturer_ok & listing_ok].copy()


def find_fertilizer_product_matches(products: pd.DataFrame, grade_label: str) -> pd.DataFrame:
    if products.empty or not str(grade_label).strip():
        return products.iloc[0:0].copy()
    return products[products["grade_label"].str.strip().str.casefold().eq(grade_label.strip().casefold())].copy()


def render_fertilizer_product_matches(products: pd.DataFrame, grade_label: str) -> None:
    matches = find_fertilizer_product_matches(products, grade_label)
    if matches.empty:
        st.info(tr("No fertilizer brand is listed for this composition in the verified product catalog."))
        return
    st.subheader(tr("Brand product matches"))
    st.caption(tr("This is a product-composition lookup, not a crop-specific dose. Use a grade only when it matches your soil test or local crop recommendation."))
    for _, item in matches.iterrows():
        with st.container(border=True):
            st.markdown(f"### {item['brand_name']} · {item['product_name']}")
            st.write(f"**{tr('Company')}:** {item['company']}")
            st.write(f"**{tr('Product composition')}:** {item['composition']}")
            st.write(f"**{tr('Product type / application')}:** {item['application_type']}")
            st.caption(tr("Manufacturer-listed in India; local dealer stock is not checked. Confirm the product composition and availability with a licensed dealer."))
            links = st.columns(2)
            links[0].link_button(tr("Manufacturer product page"), item["manufacturer_url"], use_container_width=True)
            if item["market_listing_url"].strip():
                links[1].link_button(tr("Market listing"), item["market_listing_url"], use_container_width=True)


MUP_USE_COLUMNS = {
    "category", "crop", "target_issue", "active_composition", "source_document", "source_page",
}


def load_dataset_pest_matches() -> pd.DataFrame:
    """Load pest-name vocabulary cross-referenced to existing crop-specific MUP rows."""
    columns = ["pest_name", "crop", "category", "target_issue"]
    if not DATASET_PEST_MATCHES.exists():
        return pd.DataFrame(columns=columns)
    try:
        matches = pd.read_csv(DATASET_PEST_MATCHES, dtype=str).fillna("")
    except (OSError, pd.errors.ParserError, UnicodeDecodeError):
        return pd.DataFrame(columns=columns)
    if not set(columns).issubset(matches.columns):
        return pd.DataFrame(columns=columns)
    complete = matches[columns].apply(lambda column: column.astype(str).str.strip().ne("")).all(axis=1)
    return matches.loc[complete, columns].drop_duplicates().copy()


def load_mup_registered_uses() -> pd.DataFrame:
    """Read crop-specific active compositions parsed from the supplied MUP tables."""
    if not MUP_USE_CATALOG.exists():
        return pd.DataFrame(columns=sorted(MUP_USE_COLUMNS))
    try:
        uses = pd.read_csv(MUP_USE_CATALOG, dtype=str).fillna("")
    except (OSError, pd.errors.ParserError, UnicodeDecodeError):
        return pd.DataFrame(columns=sorted(MUP_USE_COLUMNS))
    if not MUP_USE_COLUMNS.issubset(uses.columns):
        return pd.DataFrame(columns=sorted(MUP_USE_COLUMNS))
    complete = uses[list(MUP_USE_COLUMNS)].apply(lambda column: column.astype(str).str.strip().ne("" )).all(axis=1)
    non_field = uses["target_issue"].str.contains(
        r"warehouse|godown|grain store|storage|fumigat|\brat\b|\bmouse\b|rodent|wood|plywood|veneer|termite|rice moth|almond moth|oilseeds",
        case=False, regex=True, na=False,
    )
    bad_text = uses["target_issue"].str.contains(
        r"common name of|weed species|waiting period|dilution in water|\bformulation\b|^\s*(?:the pest|the disease)\s*$",
        case=False, regex=True, na=False,
    )
    uses = uses[complete & ~non_field & ~bad_text].copy()
    uses["category"] = uses["category"].str.strip()
    uses["crop"] = uses["crop"].str.strip()
    uses["target_issue"] = uses["target_issue"].str.replace(r"\s+", " ", regex=True).str.strip(" ;,.")
    uses["active_composition"] = uses["active_composition"].str.replace(r"\s+", " ", regex=True).str.strip()
    return uses.drop_duplicates(subset=["category", "crop", "target_issue", "active_composition", "source_document", "source_page"])


def normalize_issue_phrase(value: str) -> str:
    text = str(value).casefold().replace("&", " and ")
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"\bwhite\s+fly\b", "whitefly", text)
    text = re.sub(r"\bboll\s+worms?\b", "bollworm", text)
    text = re.sub(r"\bfall\s+army\s+worm\b", "fall armyworm", text)
    text = re.sub(r"\bsemi\s+loopers?\b", "semilooper", text)
    text = re.sub(r"\bshoot\s+and\s+fruit\s+borer\b", "fruit shoot borer", text)
    text = re.sub(r"\bfruit\s+and\s+shoot\s+borer\b", "fruit shoot borer", text)
    text = re.sub(r"\band\b", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    words = []
    for word in text.split():
        if len(word) > 4 and word.endswith("ies"):
            word = f"{word[:-3]}y"
        elif len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        words.append(word)
    return " ".join(words)


def issue_terms(value: str) -> list[str]:
    """Split a manufacturer-listed target into the individual supported pests."""
    terms = re.split(r"[,;/]", str(value), flags=re.I)
    return [phrase for term in terms if (phrase := normalize_issue_phrase(term))]


def contains_issue_term(full_target: str, candidate_term: str) -> bool:
    """Check a normalized pest name as a whole word phrase within a grouped MUP target."""
    full_words = normalize_issue_phrase(full_target).split()
    candidate_words = normalize_issue_phrase(candidate_term).split()
    if not full_words or not candidate_words or len(candidate_words) > len(full_words):
        return False
    return any(
        full_words[index:index + len(candidate_words)] == candidate_words
        for index in range(len(full_words) - len(candidate_words) + 1)
    )


def find_mup_use_matches(uses: pd.DataFrame, crop: str, category: str, target_issue: str, other_issue: bool = False) -> pd.DataFrame:
    """Match a listed issue exactly, or match explicit user terms to a listed MUP target."""
    if uses.empty or not str(target_issue).strip():
        return uses.iloc[0:0].copy()
    crop_uses = uses[
        uses["crop"].str.strip().str.casefold().eq(crop.strip().casefold())
        & uses["category"].str.strip().str.casefold().eq(category.strip().casefold())
    ].copy()
    requested = normalize_issue_phrase(target_issue)
    if not other_issue:
        return crop_uses[crop_uses["target_issue"].map(normalize_issue_phrase).eq(requested)].copy()
    if len(requested) < 4:
        return crop_uses.iloc[0:0].copy()
    matched = crop_uses["target_issue"].map(normalize_issue_phrase).map(
        lambda listed: bool(listed) and (requested in listed or listed in requested)
    )
    return crop_uses[matched].copy()


def chemical_composition_signature(value: str) -> tuple[str, tuple[float, ...], str] | None:
    text = str(value).casefold()
    form_match = re.search(r"\b(EC|SC|WG|WP|SP|SG|GR|DF|OD|SL|FS|ME|BB|DP|ZC|EW|CS|WSP|AS|LF|CG|WDG|DC|SE)\b", text, re.I)
    percentages = tuple(round(float(number), 4) for number in re.findall(r"(\d+(?:\.\d+)?)\s*%", text))
    first_percent = re.search(r"\d+(?:\.\d+)?\s*%", text)
    name = text[:first_percent.start()] if first_percent else text
    name = re.sub(r"\b(?:w/w|w/v|a\.i\.?|technical)\b", " ", name)
    name = re.sub(r"\d+(?:\.\d+)?", " ", name)
    name = re.sub(r"[^a-z]+", " ", name)
    name = " ".join(name.split())
    if not name or not percentages or not form_match:
        return None
    return name, percentages, form_match.group(1).upper()


def find_mup_brand_matches(comparisons: pd.DataFrame, crop: str, target_issue: str, composition: str) -> pd.DataFrame:
    """Show brands only for a label-listed crop, pest, strength, and formulation."""
    if comparisons.empty:
        return comparisons.iloc[0:0].copy()
    target = normalize_issue_phrase(target_issue)
    wanted_signature = chemical_composition_signature(composition)
    if not target or not wanted_signature:
        return comparisons.iloc[0:0].copy()
    crop_aliases = {
        "chickpea": {"chickpea", "bengal gram"},
        "pigeon pea": {"pigeon pea", "redgram"},
        "green gram": {"green gram", "greengram"},
    }
    requested_crops = crop_aliases.get(crop.strip().casefold(), {crop.strip().casefold()})
    eligible = comparisons[
        comparisons["crop"].str.strip().str.casefold().isin(requested_crops)
    ].copy()
    def brand_matches(row: pd.Series) -> bool:
        brand_signature = chemical_composition_signature(row["active_ingredient"])
        brand_terms = issue_terms(row["target_issue"])
        same_issue = any(contains_issue_term(target_issue, term) for term in brand_terms)
        return bool(same_issue and brand_signature == wanted_signature)
    return eligible[eligible.apply(brand_matches, axis=1)].copy()


def render_mup_recommendations(uses: pd.DataFrame, brands: pd.DataFrame, crop: str, category: str, target_issue: str, other_issue: bool = False) -> None:
    matches = find_mup_use_matches(uses, crop, category, target_issue, other_issue=other_issue)
    if matches.empty:
        st.info(tr("No MUP match was found. Enter the pest or disease name as it appears on a crop advisory, or ask your local KVK to identify the issue."))
        return
    matches = matches.drop_duplicates(subset=["active_composition"])
    st.subheader(tr("Registered composition matches"))
    st.caption(tr("This is an MUP registered-use match, not an efficacy ranking. The MUP confirms crop and target uses; it does not name commercial brands or compare their effectiveness."))
    st.caption(tr("MUP registered-use matches are shown below. Check the original pack label for the current dose, timing, safety directions, and harvest interval."))
    mapped = []
    other = []
    for _, item in matches.iterrows():
        brand_matches = find_mup_brand_matches(brands, crop, item["target_issue"], item["active_composition"])
        if not brand_matches.empty:
            product_fields = [
                "brand_name", "company", "active_ingredient", "company_claim_url",
                "label_rate", "label_water_volume", "label_url",
            ]
            consolidated = []
            for _, product_rows in brand_matches.groupby(product_fields, sort=False, dropna=False):
                product = product_rows.iloc[0].copy()
                product["target_issue"] = "; ".join(dict.fromkeys(product_rows["target_issue"].astype(str)))
                consolidated.append(product)
            brand_matches = pd.DataFrame(consolidated).reset_index(drop=True)
        (mapped if not brand_matches.empty else other).append((item, brand_matches))

    def show_use(item: pd.Series, brand_matches: pd.DataFrame) -> None:
        with st.container(border=True):
            st.markdown(f"### {item['active_composition']}")
            st.write(f"**{tr('Pest or disease')}:** {item['target_issue']}")
            st.caption(f"{tr('MUP source')}: {item['source_document']} · page {item['source_page']} · {tr('MUP document dated 30 September 2026')}")
            if brand_matches.empty:
                st.caption(tr("No verified brand mapping was found for this exact composition and crop issue."))
            else:
                st.markdown(f"**{tr('Verified brand mapping')}**")
                for _, brand in brand_matches.iterrows():
                    st.markdown(f"**{brand['brand_name']}** · {brand['company']}")
                    st.write(f"**{tr('Active ingredient')}:** {brand['active_ingredient']}")
                    st.write(f"**{tr('Company-listed crop and target')}:** {brand['crop']} · {brand['target_issue']}")
                    st.write(f"{tr('Company product claim')}: {brand['company_claim']}")
                    st.caption(tr("Manufacturer-listed in India; local dealer stock is not checked. Confirm the product composition and availability with a licensed dealer."))
                    if str(brand.get("label_rate", "")).strip():
                        st.write(f"{tr('Registered label rate')}: {brand['label_rate']}")
                        if str(brand.get("label_water_volume", "")).strip():
                            st.write(f"{tr('Label spray water')}: {brand['label_water_volume']}")
                    st.link_button(
                        tr("Company product claim"), brand["company_claim_url"], use_container_width=True,
                        key=f"mup-brand-{crop}-{item['active_composition']}-{brand['brand_name']}",
                    )
                    if str(brand.get("label_url", "")).strip():
                        st.link_button(
                            tr("PPQS label source"), brand["label_url"], use_container_width=True,
                            key=f"mup-label-{crop}-{item['active_composition']}-{brand['brand_name']}",
                        )
                st.caption(tr("Brand information is a company claim, not independent comparative efficacy evidence. Confirm the current pack label before use."))

    for item, brand_matches in mapped:
        show_use(item, brand_matches)
    if other:
        with st.expander(tr("Other MUP-registered composition options ({count})").format(count=len(other)), expanded=False):
            for item, brand_matches in other:
                show_use(item, brand_matches)


def render_protection_advisor(crops: list[str], default_crop: str, profile: dict) -> None:
    """Show MUP-backed pesticide choices and source-backed fertilizer products."""
    st.header(tr("Plan a safer crop-protection and fertilizer choice"))
    st.caption(tr("Source-linked pesticide and fertilizer guidance"))
    st.caption(tr("Choose a crop and product type. For pesticides, select the listed pest or disease. For fertilizer, select the grade from your soil test or crop plan."))
    catalog, catalog_error = load_protection_catalog()
    guidance = load_advisory_guidance()
    rates = load_fertilizer_rates()
    fertilizer_products = load_fertilizer_product_catalog()
    mup_uses = load_mup_registered_uses()
    brand_comparisons = load_brand_comparisons()
    dataset_pest_matches = load_dataset_pest_matches()
    if catalog_error:
        st.error(catalog_error)
    crop_options = sorted(set(str(crop) for crop in crops) | set(mup_uses.get("crop", pd.Series(dtype=str)).tolist()), key=str.casefold)
    if not crop_options:
        st.info(tr("No pesticide use is listed for this crop and group in the uploaded MUP tables."))
        return
    default_index = crop_options.index(default_crop) if default_crop in crop_options else 0
    crop_col, type_col = st.columns(2)
    with crop_col:
        crop = st.selectbox(tr("Crop"), crop_options, index=default_index, key="advisor_crop")
    with type_col:
        selected_type = st.selectbox(tr("Product type"), [tr("Pesticide"), tr("Fertilizer")], key="advisor_type")
    product_type = "Pesticide" if selected_type == tr("Pesticide") else "Fertilizer"

    selected_category = ""
    selected_fertilizer_grade = ""
    target_issue = ""
    other_issue = False
    if product_type == "Pesticide":
        category_order = ["Insecticide", "Bio-insecticide", "Fungicide", "Bio-fungicide", "Herbicide"]
        available_categories = [category for category in category_order if not mup_uses.empty and mup_uses["category"].eq(category).any()]
        if not available_categories:
            available_categories = ["Insecticide"]
        category_labels = {category: tr(category) for category in available_categories}
        category_col, issue_col = st.columns(2)
        with category_col:
            category_label = st.selectbox(tr("Pesticide group"), list(category_labels.values()), key="advisor_mup_category")
        selected_category = next((key for key, label in category_labels.items() if label == category_label), available_categories[0])
        crop_group_uses = mup_uses[
            mup_uses["crop"].str.strip().str.casefold().eq(crop.strip().casefold())
            & mup_uses["category"].str.strip().str.casefold().eq(selected_category.casefold())
        ] if not mup_uses.empty else mup_uses
        issue_options = sorted(crop_group_uses["target_issue"].drop_duplicates().tolist(), key=str.casefold)
        issue_options.append("Other (describe)")
        issue_labels = {option: tr(option) for option in issue_options}
        with issue_col:
            issue_choice_label = st.selectbox(tr("Pest or disease"), list(issue_labels.values()), key="advisor_issue_choice")
        target_issue = next((key for key, label in issue_labels.items() if label == issue_choice_label), issue_choice_label)
        other_issue = target_issue == "Other (describe)"
        if other_issue:
            known_pests = dataset_pest_matches[
                dataset_pest_matches["crop"].str.strip().str.casefold().eq(crop.strip().casefold())
                & dataset_pest_matches["category"].str.strip().str.casefold().eq(selected_category.casefold())
            ]["pest_name"].drop_duplicates().tolist() if not dataset_pest_matches.empty else []
            if known_pests:
                pest_choice = st.selectbox(
                    tr("Dataset pest name (optional)"),
                    [tr("Type a name")] + sorted(known_pests, key=str.casefold),
                    key="advisor_dataset_pest_name",
                )
            else:
                pest_choice = tr("Type a name")
            if pest_choice == tr("Type a name"):
                target_issue = st.text_input(
                    tr("For Other, enter the pest or disease name"),
                    placeholder=tr("Example: fruit borer or powdery mildew"),
                    key="advisor_custom_issue",
                ).strip()
            else:
                target_issue = pest_choice
                st.session_state.pop("advisor_custom_issue", None)
        else:
            st.session_state.pop("advisor_custom_issue", None)
    else:
        target_issue = "General nutrient planning"
        st.caption(tr("Select a fertilizer grade from your Soil Health Card, soil test, or local crop recommendation. The brand list does not calculate a crop dose."))
        grade_options = sorted(fertilizer_products.get("grade_label", pd.Series(dtype=str)).drop_duplicates().tolist(), key=str.casefold)
        grade_prompt = "Choose a fertilizer grade"
        grade_labels = {grade_prompt: tr(grade_prompt), **{grade: tr(grade) for grade in grade_options}}
        grade_choice_label = st.selectbox(
            tr("Fertilizer grade / composition"), list(grade_labels.values()), key="advisor_fertilizer_grade",
        )
        selected_fertilizer_grade = next(
            (key for key, label in grade_labels.items() if label == grade_choice_label and key != grade_prompt), "",
        )

    stage_labels = {}
    season_labels = {}
    if product_type == "Pesticide":
        stage_options = ["Seedling", "Vegetative", "Flowering", "Fruiting", "Not sure"]
        stage_labels = {option: tr(option) for option in stage_options}
        growth_stage_label = st.selectbox(tr("Growth stage"), list(stage_labels.values()), key="advisor_growth_stage")
    else:
        season_options = ["Kharif", "Rabi", "Zaid", "Other season", "Not sure"]
        season_labels = {option: tr(option) for option in season_options}
        season_label = st.selectbox(tr("Season"), list(season_labels.values()), key="advisor_season")
    st.caption(f"{tr('District')}: {profile.get('district', '')}, {profile.get('state', '')} · {tr('Soil type')}: {tr(profile.get('soil_type', 'Not sure'))}")
    submitted = st.button(tr("Find guidance"), type="primary", use_container_width=True)

    if submitted:
        if other_issue and not target_issue:
            st.warning(tr("Other must include a pest or disease name before searching."))
        else:
            recommendation = None if other_issue else find_advisory_guidance(guidance, product_type, crop, target_issue)
            if recommendation is not None:
                st.subheader(tr("Source-linked guidance"))
                st.markdown(f"### {tr(recommendation['title'])}")
                st.markdown(f"**{tr('Suggested field actions')}**")
                st.write(tr(recommendation["action"]))
                st.caption(tr("Open the current ICAR source and confirm local suitability before acting."))
                st.link_button(tr(recommendation["source_label"]), recommendation["source_url"], use_container_width=True)
                st.caption(f"{tr('Source date')}: {recommendation['source_date']}")

            if product_type == "Pesticide":
                render_mup_recommendations(mup_uses, brand_comparisons, crop, selected_category, target_issue, other_issue=other_issue)
                growth_stage = next((key for key, label in stage_labels.items() if label == growth_stage_label), "Not sure")
                matches = find_label_matches(catalog, crop, target_issue, growth_stage)
                if not matches.empty:
                    st.subheader(tr("Official label match"))
                    st.caption(tr("This is a registered label match, not a best-product prediction. Brand-specific efficacy comparisons and local price comparisons are not available."))
                    for _, item in matches.iterrows():
                        with st.container(border=True):
                            st.markdown(f"### {item['product_name']}")
                            st.markdown(f"**{tr('Company')}: {item['company']}**")
                            if str(item.get("brand_name", "")).strip():
                                st.caption(f"{tr('Brand')}: {item['brand_name']}")
                            st.caption(f"{tr('Active ingredient')}: {item['active_ingredient']}")
                            dose_col, water_col = st.columns(2)
                            dose_col.metric(tr("Label application rate"), item["label_rate"])
                            water_col.metric(tr("Spray water volume"), item["water_volume"])
                            details_left, details_right = st.columns(2)
                            details_left.write(f"**{tr('Pre-harvest interval')}:** {item['pre_harvest_days']:g} {tr('days')}")
                            details_right.write(f"**{tr('Re-entry interval')}:** {item['re_entry_hours']:g} {tr('hours')}")
                            st.write(f"**{tr('Label crop stage')}:** {item['crop_stage']}")
                            st.write(f"**{tr('Maximum applications')}:** {item['max_applications']:g} · **{tr('Application interval')}:** {item['application_interval']}")
                            st.warning(f"{tr('Safety information from label')}: {item['safety_note']}")
                            st.link_button(tr("PPQS label source"), item["label_url"], use_container_width=True)
                            st.caption(f"{tr('Source checked')}: {item['source_checked_on']} · {item['source_name']}")
                    st.caption(tr("These are exact label details, not a comparative recommendation. Confirm the registration and all directions on the original product pack before purchase or use."))
            else:
                fertilizer_match = find_fertilizer_rate(rates, crop, str(profile.get("state", "")), next((key for key, label in season_labels.items() if label == season_label), "Not sure"))
                if fertilizer_match is not None:
                    st.subheader(tr("Rate from the regional fertilizer source"))
                    st.metric(
                        tr("N:P₂O₅:K₂O nutrient rate (kg/ha)"),
                        f"{fertilizer_match['n_kg_ha']:g}:{fertilizer_match['p2o5_kg_ha']:g}:{fertilizer_match['k2o_kg_ha']:g}",
                    )
                    left, right = st.columns(2)
                    left.write(f"**{tr('Farmyard manure')}:** {fertilizer_match['fym_rate']}")
                    right.write(f"**{tr('Additional input')}:** {fertilizer_match['other_input']}")
                    st.write(f"{fertilizer_match['source_note']}")
                    st.warning(tr("This is a regional nutrient schedule, not a fertilizer-bag rate. Adjust it using your current Soil Health Card and local KVK or university advice."))
                    st.link_button(f"{tr(fertilizer_match['source_label'])} ({fertilizer_match['source_year']})", fertilizer_match["source_url"], use_container_width=True)
                else:
                    st.info(tr("No crop, state, and season-matched fertilizer rate is in the verified dataset. Use a current soil test and local KVK or State Agricultural University recommendation; no rate has been guessed."))
                    if recommendation is None:
                        st.write(tr("Use a current Soil Health Card or soil-test report to plan balanced nutrients for the crop and growth stage. Ask your local KVK or State Agricultural University for the applicable recommendation; soil texture alone cannot determine a safe fertilizer product or rate."))
                if selected_fertilizer_grade:
                    render_fertilizer_product_matches(fertilizer_products, selected_fertilizer_grade)
                else:
                    st.info(tr("Choose a fertilizer grade to see branded products with that composition."))

    st.caption(tr("This is practical guidance, not a diagnosis. If symptoms are uncertain or spreading, consult your local KVK before treatment."))
    source_col1, source_col2 = st.columns(2)
    with source_col1:
        st.link_button(
            tr("Open CIB&RC registration information"),
            "https://ppqs.gov.in/registration-committee",
            use_container_width=True,
        )
    with source_col2:
        st.link_button(
            tr("Open ICAR crop-protection guidance"),
            "https://icar.gov.in/sites/default/files/2023-02/Selected-Agricultural-Technologies-A%20Compendium.pdf",
            use_container_width=True,
        )


def render_dashboard() -> None:
    user = st.session_state["authenticated_user"]
    st.markdown('<div class="agrisense-header-brand">🌾 AgriSense</div>', unsafe_allow_html=True)
    with st.popover(f"📘 {tr('How to use')}", key="header_how_to_use"):
        render_how_to_use_box()
    st.title(tr("Good to see you, {user}").format(user=user))
    st.caption(tr("AgriSense helps farmers compare local mandi prices and see weather-aware planning guidance."))
    with st.sidebar:
        render_language_picker(show_label=True)
        st.header(tr("Filters"))
        st.session_state.setdefault("dark_mode", False)
        dark_mode = st.toggle(tr("🌙 Dark mode"), key="dark_mode")
        apply_green_theme(dark_mode)
        st.write(f"**{tr('Signed in as')}: {user}**")
        if st.button(tr("Sign out"), use_container_width=True):
            st.session_state.pop("authenticated_user", None)
            st.rerun()

    try:
        df = load_data(None, str(DEFAULT_DATA))
    except (OSError, pd.errors.ParserError, ValueError) as exc:
        st.error(tr("Could not load the price data: {error}").format(error=exc))
        st.stop()

    if df.empty or df["State"].dropna().empty or df["Commodity"].dropna().empty:
        st.error(tr("This file does not contain enough usable crop and location data to build your farm profile."))
        st.stop()
    profile = get_farmer_profile(user)
    if not profile or st.session_state.get("editing_profile", False):
        render_farmer_setup(user, df, profile)
        st.stop()
    weather_result = get_profile_weather(profile)
    weather_factor, weather_reason = weather_price_factor(weather_result[1]) if weather_result else (1.0, tr("Weather unavailable"))

    with st.sidebar:
        st.divider()
        st.markdown(f"**{tr('Your farm profile')}**")
        st.caption(f"{profile['crop']} · {profile['district']}, {profile['state']}")
        st.caption(f"{profile['farm_size_acres']:g} {tr('acres')} · {tr(profile['irrigation'])} {tr('water')}")
        st.caption(f"{tr('Soil')}: {tr(profile['soil_type'])}")
        if st.button(tr("Edit farm profile"), use_container_width=True):
            st.session_state["editing_profile"] = True
            st.rerun()

    st.caption(tr("Your dashboard is set up for **{crop}** in **{district}, {state}**.").format(
        crop=profile["crop"], district=profile["district"], state=profile["state"]))

    commodity_options = sorted(df["Commodity"].dropna().unique())
    if not commodity_options:
        st.error(tr("No usable crop names were found in this CSV."))
        st.stop()
    crop_index = commodity_options.index(profile["crop"]) if profile["crop"] in commodity_options else 0
    selected_commodity = st.sidebar.selectbox(tr("Crop / commodity"), commodity_options, index=crop_index,
                                               help=tr("Choose the crop to compare across mandis."))
    commodity_df = df[df["Commodity"] == selected_commodity]
    state_options = sorted(commodity_df["State"].dropna().unique())
    state_default = [profile["state"]] if profile["state"] in state_options else state_options
    selected_states = st.sidebar.multiselect(tr("State"), state_options, default=state_default)
    filtered = commodity_df[commodity_df["State"].isin(selected_states)]

    districts = sorted(filtered["District"].dropna().unique())
    district_default = [profile["district"]] if profile["district"] in districts else districts
    selected_districts = st.sidebar.multiselect(tr("District"), districts, default=district_default)
    filtered = filtered[filtered["District"].isin(selected_districts)]

    selected_varieties = None
    varieties = sorted(filtered["Variety"].dropna().unique()) if "Variety" in filtered else []
    if varieties:
        selected_varieties = st.sidebar.multiselect(tr("Variety"), varieties, default=varieties)
        filtered = filtered[filtered["Variety"].isin(selected_varieties)]

    selected_view = st.radio(
        tr("Dashboard view"),
        [tr("Market dashboard"), tr("Pesticide & fertilizer advisor")],
        horizontal=True,
        label_visibility="collapsed",
        key="main_dashboard_view",
    )
    if selected_view == tr("Pesticide & fertilizer advisor"):
        render_protection_advisor(commodity_options, selected_commodity, profile)
        return

    snapshot = get_current_dashboard_prices(
        selected_commodity, selected_states, selected_districts, selected_varieties, filtered,
    )
    latest_date = snapshot["Arrival_Date"].max() if not snapshot.empty else pd.NaT
    market_count = snapshot["Market"].nunique()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(tr("Latest available report date"), latest_date.strftime("%d %b %Y") if pd.notna(latest_date) else "—")
    col2.metric(tr("Markets in view"), f"{market_count:,}")
    col3.metric(tr("Average modal price"), f"₹{snapshot['Modal Price'].mean():,.0f}" if not snapshot.empty else "—")
    col4.metric(tr("Records in view"), f"{len(snapshot):,}")
    if not snapshot.empty and snapshot["Price source"].eq("Bundled snapshot").any():
        st.warning(tr("Current mandi reports are unavailable for some selected filters. Rows marked Bundled snapshot use the saved dataset date shown in the table."))
    elif not snapshot.empty:
        st.caption(tr("The latest published mandi reports are shown where available. Report dates can differ by mandi because arrivals are published on different schedules."))

    st.subheader(tr("Market comparison: {crop}").format(crop=selected_commodity))
    if snapshot.empty:
        st.info(tr("No records match these filters. Try selecting another state or district in the sidebar."))
    else:
        price_fields = {name: (name, "mean") for name in ("Min Price", "Max Price") if name in snapshot}
        price_fields["Modal Price"] = ("Modal Price", "mean")
        price_fields["Data date"] = ("Arrival_Date", "max")
        price_fields["Price source"] = ("Price source", "first")
        compare = snapshot.groupby(["State", "District", "Market"], as_index=False).agg(**price_fields)
        compare["Data date"] = pd.to_datetime(compare["Data date"]).dt.strftime("%d %b %Y")
        compare["Price source"] = compare["Price source"].map(tr)
        compare["Reported price (₹/quintal)"] = compare["Modal Price"].round(0)
        compare["Weather-adjusted guide (₹/quintal)"] = compare["Reported price (₹/quintal)"]
        home_weather = (compare["State"].eq(profile["state"]) & compare["District"].eq(profile["district"]))
        compare.loc[home_weather, "Weather-adjusted guide (₹/quintal)"] = (
            compare.loc[home_weather, "Reported price (₹/quintal)"] * weather_factor
        ).round(0)
        compare["Modal Price"] = compare["Reported price (₹/quintal)"]
        rank_price = "Weather-adjusted guide (₹/quintal)"
        compare = compare.sort_values(rank_price, ascending=False)
        high, low = compare.iloc[0], compare.iloc[-1]
        home_markets = compare[(compare["State"] == profile["state"]) & (compare["District"] == profile["district"])]
        recommendation = home_markets.iloc[0] if not home_markets.empty else high
        with st.container(border=True):
            st.markdown(f"### {tr('⭐ Best mandi match for your filters')}")
            rec_col1, rec_col2, rec_col3 = st.columns([2, 1, 1])
            rec_col1.markdown(f"**{recommendation['Market']}**  \n{recommendation['District']}, {recommendation['State']}")
            rec_col2.metric(tr("Weather-adjusted guide"), f"₹{recommendation[rank_price]:,.0f}/क्विंटल" if st.session_state.get("ui_language") == "हिन्दी" else f"₹{recommendation[rank_price]:,.0f}/quintal")
            rec_col3.metric(tr("Data date"), recommendation["Data date"])
            if not home_markets.empty:
                caption = tr("Based on a reported mandi price of ₹{price:,.0f}/quintal. Weather signal: {reason}. This is a planning guide, not a market quote.")
                st.caption(caption.format(price=recommendation["Reported price (₹/quintal)"], reason=weather_reason))
            else:
                caption = tr("Your home district has no matching record in this data view. Showing the highest reported price in your selected filters for {crop}. Compare transport, quality, and arrivals before choosing a market.")
                st.caption(caption.format(crop=selected_commodity))
            if low["Market"] != high["Market"]:
                caption = tr("Price range in selected markets: ₹{low:,.0f}–₹{high:,.0f}/quintal.")
                st.caption(caption.format(low=low["Modal Price"], high=high["Modal Price"]))
        st.caption(tr("Each bar shows the reported price guide for a selected mandi. Hover or tap a bar to read its value."))
        chart_data = compare.head(25).sort_values(rank_price)
        st.markdown(market_price_bars(chart_data, rank_price, dark_mode), unsafe_allow_html=True)
        caption = tr("Weather guide applies only to your home district. Rule of thumb: +1.5% for 5–19 mm forecast rain, +3% for 20+ mm, and +1% for forecast highs of 38°C or more. Signal: {reason}. Other districts show reported prices unchanged.")
        st.caption(caption.format(reason=weather_reason))
        st.dataframe(display_columns(compare), use_container_width=True, hide_index=True, height=420)
        st.download_button(
            tr("Download filtered market comparison (CSV)"),
            compare.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{selected_commodity.lower().replace(' ', '-')}-market-comparison.csv",
            mime="text/csv",
        )

    previous_data = df if df["Arrival_Date"].nunique() > 1 else None
    if previous_data is None and PRIOR_DAY_DATA.exists():
        try:
            previous_data = load_data(None, str(PRIOR_DAY_DATA))
        except (OSError, pd.errors.ParserError, ValueError):
            previous_data = None
    if previous_data is not None and not snapshot.empty and not snapshot["Price source"].eq("Mandi API").any():
        prior_filtered = previous_data[previous_data["Commodity"] == selected_commodity]
        prior_filtered = prior_filtered[prior_filtered["State"].isin(selected_states)]
        prior_filtered = prior_filtered[prior_filtered["District"].isin(selected_districts)]
        if selected_varieties is not None and "Variety" in prior_filtered:
            prior_filtered = prior_filtered[prior_filtered["Variety"].isin(selected_varieties)]
        changes, previous_date = build_daily_price_changes(snapshot, prior_filtered)
        if not changes.empty:
            st.subheader(tr("Price movement since the previous report"))
            caption = tr("Compares matching market, crop, variety, and grade records from {start} to {end}. This is historical movement, not a forecast.")
            st.caption(caption.format(start=f"{previous_date:%d %b %Y}", end=f"{latest_date:%d %b %Y}"))
            rising = int((changes["Change (₹/quintal)"] > 0).sum())
            falling = int((changes["Change (₹/quintal)"] < 0).sum())
            unchanged = int((changes["Change (₹/quintal)"].round(2) == 0).sum())
            move_cols = st.columns(4)
            move_cols[0].metric(tr("Markets matched"), f"{len(changes):,}")
            move_cols[1].metric(tr("Prices higher"), f"{rising:,}")
            move_cols[2].metric(tr("Prices lower"), f"{falling:,}")
            move_cols[3].metric(tr("Unchanged"), f"{unchanged:,}")
            st.dataframe(display_columns(changes.round({"Previous modal price": 0, "Latest modal price": 0,
                                        "Change (₹/quintal)": 0, "Change (%)": 1})),
                         use_container_width=True, hide_index=True)
        else:
            st.info(tr("No like-for-like market records are available to compare with the previous report."))

    with st.expander(tr("Latest published mandi prices"), expanded=True):
        render_live_price_feed(selected_commodity, commodity_options, profile, weather_factor)

    st.subheader(tr("Last 30 days price trend"))
    today = datetime.now().date()
    history_start = today - timedelta(days=30)
    api_history = get_dashboard_price_history(
        selected_commodity, selected_states, history_start.isoformat(), today.isoformat(),
    )
    if not api_history.empty:
        st.caption(tr("Reported state-average modal prices from the Mandi API; dates follow published mandi arrivals."))
        history = api_history.groupby(["Arrival Date", "State"], as_index=False)["Modal Price"].mean()
        history_chart = px.line(
            history, x="Arrival Date", y="Modal Price", color="State", markers=True,
            title=tr("Last 30 days price trend"),
        )
        history_chart.update_layout(
            xaxis_title=tr("Mandi report date"), yaxis_title=tr("Modal price (₹/quintal)"),
            template="plotly_dark" if dark_mode else "plotly_white",
        )
        st.plotly_chart(history_chart, use_container_width=True)
    else:
        st.caption(tr("Live 30-day history is unavailable. Showing only the saved price dates."))
        history_data = df
        if df["Arrival_Date"].nunique() < 2 and PRIOR_DAY_DATA.exists():
            try:
                prior_day = load_data(None, str(PRIOR_DAY_DATA))
                history_data = pd.concat([prior_day, df], ignore_index=True)
            except (OSError, pd.errors.ParserError, ValueError):
                history_data = df
        history_filtered = history_data[history_data["Commodity"] == selected_commodity]
        history_filtered = history_filtered[history_filtered["State"].isin(selected_states)]
        history_filtered = history_filtered[history_filtered["District"].isin(selected_districts)]
        history_filtered = history_filtered[
            history_filtered["Arrival_Date"].between(pd.Timestamp(history_start), pd.Timestamp(today))
        ]
        if selected_varieties is not None and "Variety" in history_filtered:
            history_filtered = history_filtered[history_filtered["Variety"].isin(selected_varieties)]
        if history_filtered["Arrival_Date"].nunique() < 2:
            st.info(tr("Historical chart appears when multiple reporting dates are available."))
        else:
            history = history_filtered.groupby("Arrival_Date", as_index=False)["Modal Price"].mean()
            history_chart = px.line(
                history, x="Arrival_Date", y="Modal Price", markers=True,
                title=tr("Last 30 days price trend"),
            )
            history_chart.update_layout(
                xaxis_title=tr("Mandi report date"), yaxis_title=tr("Modal price (₹/quintal)"),
                template="plotly_dark" if dark_mode else "plotly_white",
            )
            st.plotly_chart(history_chart, use_container_width=True)

    st.caption(tr("Decision support only. Market prices vary; verify current prices with the selected mandi."))


initialize_user_store()
st.session_state.setdefault("authenticated_user", None)
if st.session_state["authenticated_user"]:
    render_dashboard()
else:
    apply_green_theme(st.session_state.get("dark_mode", False))
    render_login_page()
