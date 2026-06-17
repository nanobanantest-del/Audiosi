import os
import zipfile
from flask import Flask, request, send_file, render_template_string
from pydub import AudioSegment
from pydub.silence import split_on_silence
from werkzeug.utils import secure_filename

app = Flask(__name__)

# Folders for processing
UPLOAD_FOLDER = 'uploads'
EXTRACT_FOLDER = 'extracted'
PROCESSED_FOLDER = 'processed'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Create folders if they don't exist
for folder in [UPLOAD_FOLDER, EXTRACT_FOLDER, PROCESSED_FOLDER]:
    os.makedirs(folder, exist_ok=True)

# HTML UI
HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Bulk Audio Silence Remover</title>
    <style>
        body { font-family: Arial, sans-serif; padding: 40px; background-color: #f4f4f9; }
        .container { max-width: 600px; margin: auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 8px rgba(0,0,0,0.1); }
        h2 { color: #333; }
        input[type="file"] { margin: 20px 0; }
        button { background-color: #4CAF50; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; font-size: 16px; }
        button:hover { background-color: #45a049; }
        #loader { display: none; margin-top: 20px; color: #555; font-weight: bold; }
    </style>
</head>
<body>
    <div class="container">
        <h2>Upload ZIP File (Audio Files)</h2>
        <p>Apni 200+ audio files ko ek ZIP me pack karein aur yahan upload karein.</p>
        <form action="/upload" method="post" enctype="multipart/form-data" onsubmit="document.getElementById('loader').style.display='block';">
            <input type="file" name="file" accept=".zip" required>
            <br>
            <button type="submit">Upload & Process</button>
        </form>
        <div id="loader">Processing started... Isme files ke size ke hisaab se kaafi waqt lag sakta hai. Kripya page ko refresh na karein.</div>
    </div>
</body>
</html>
"""

def remove_silence(input_path, output_path):
    # Audio load karein
    audio = AudioSegment.from_file(input_path)
    
    # Silence remove logic (Aap in values ko adjust kar sakte hain)
    audio_chunks = split_on_silence(audio, 
        min_silence_len=1000, # 1 sec ki silence
        silence_thresh=-40,   # -40 dBfs se niche ki awaaz silence mani jayegi
        keep_silence=200      # 200ms ki silence har chunk ke end me rakhein smooth sound ke liye
    )
    
    if audio_chunks:
        processed_audio = sum(audio_chunks)
        processed_audio.export(output_path, format="mp3")
    else:
        # Agar koi silence nahi mili, toh original file save kardo
        audio.export(output_path, format="mp3")

@app.route('/')
def index():
    return render_template_string(HTML_PAGE)

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return 'No file part'
    file = request.files['file']
    if file.filename == '':
        return 'No selected file'
    
    if file and file.filename.endswith('.zip'):
        filename = secure_filename(file.filename)
        zip_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(zip_path)
        
        # 1. Unzip the file
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(EXTRACT_FOLDER)
            
        # 2. Process each audio file
        processed_files = []
        for root, dirs, files in os.walk(EXTRACT_FOLDER):
            for f in files:
                if f.lower().endswith(('.mp3', '.wav', '.ogg', '.m4a')):
                    input_file_path = os.path.join(root, f)
                    output_file_path = os.path.join(PROCESSED_FOLDER, f"processed_{f}")
                    
                    print(f"Processing: {f} ...")
                    remove_silence(input_file_path, output_file_path)
                    processed_files.append(output_file_path)
        
        # 3. Zip the processed files
        output_zip_path = os.path.join(UPLOAD_FOLDER, 'processed_audios.zip')
        with zipfile.ZipFile(output_zip_path, 'w') as zipf:
            for pf in processed_files:
                zipf.write(pf, os.path.basename(pf))
                
        # 4. Clean up temporary extracted files (Optional but recommended)
        # ... cleanup logic here if needed ...
        
        # 5. Return the new ZIP file
        return send_file(output_zip_path, as_attachment=True)
    
    return 'Invalid file format. Please upload a ZIP file.'

if __name__ == '__main__':
    # Threaded=True se server thoda better handle karega, but heavy load ke liye ye local pc par hi chalana best hai.
    app.run(debug=True, threaded=True, port=5000)
