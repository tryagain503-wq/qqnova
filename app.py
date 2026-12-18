import streamlit as st

st.set_page_config(page_title="Marathon Myanmar CV Dashboard", layout="centered")
st.title("Marathon Myanmar — CV Dashboard")
st.info(
    "Hosted app က သင့်ကွန်ပျူတာထဲက Dropbox CV၊ employee နှင့် JD/JR folder တွေကို တိုက်ရိုက်ဖတ်မရပါ။ "
    "Local dashboard ကို သုံးရန် repository folder ထဲက `start_local_hr_app.ps1` ကို run လုပ်ပါ။"
)
st.markdown(
    "Local dashboard က CV list ကို position folder အလိုက်ပြပြီး employee file နဲ့ exact name match "
    "ကို စစ်ပေးပါတယ်။ CV/employee အချက်အလက်တွေကို internet ပေါ် မတင်ပါဘူး။"
)
