# 0) (optional) install ngrok
winget install ngrok.ngrok

# 1) add your NEW ngrok token (paste the new one you generated)
ngrok config add-authtoken 36szmZf1ABci4TxffuUk1eZ3O9X_87oTEpQacayPWnaZyKrYq

# 2) run Streamlit (terminal 1)
cd C:\Users\Alberto\Desktop\IA_Courses
streamlit run stream_infer.py --server.port 8501 --server.address 127.0.0.1

# 3) start ngrok tunnel (terminal 2)
ngrok http 8501


