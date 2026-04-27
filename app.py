import streamlit as st
import os
import shutil
import stat
import zipfile
from git import Repo
from groq import Groq

# Configure the Streamlit page
st.set_page_config(page_title="Bani's RepoFixer", page_icon="🚀", layout="wide")
st.title("🚀 RepoGuard: AI Bug Fixer")

# Helper function to handle Windows read-only file errors
def on_rm_error(func, path, exc_info):
    """Clears the readonly bit and re-attempts the file removal."""
    os.chmod(path, stat.S_IWRITE)
    func(path)

# Helper function to zip the fixed files
def zip_folder(folder_path, output_path):
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                zipf.write(os.path.join(root, file), 
                           os.path.relpath(os.path.join(root, file), folder_path))

def analyze_code_with_groq(file_name, content, client, model_choice):
    """Sends code to Groq and gets the fixed version."""
    system_prompt = (
        "You are an expert senior developer. Analyze the provided code for bugs, "
        "logical errors, or security flaws. Provide a 'Bug Report' and then the 'Fixed Code' "
        "enclosed in triple backticks. Keep the explanation concise."
    )
    
    user_prompt = f"File: {file_name}\nContent:\n{content}"
    
    completion = client.chat.completions.create(
        model=model_choice,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.2
    )
    return completion.choices[0].message.content


# 1. Sidebar for API Configuration
with st.sidebar:
    st.header("Settings")
    
    # Check if key exists in Streamlit Secrets
    if "GROQ_API_KEY" in st.secrets:
        groq_key = st.secrets["GROQ_API_KEY"]
        st.success("API Key loaded from Secrets!")
    else:
        # Fallback to manual input if no secret is found
        groq_key = st.text_input("Enter Groq API Key", type="password")
    
    model_choice = st.selectbox("Choose Model", ["llama-3.1-8b-instant", "llama-3.3-70b-versatile"])
    
    client = None
    if groq_key:
        client = Groq(api_key=groq_key)

# 2. Main Input Section
repo_url = st.text_input("Enter GitHub Repository URL:")

if st.button("Scan & Fix Bugs"):
    if not groq_key or not repo_url:
        st.error("Please provide both the API Key and Repository URL.")
    elif client is None:
        st.error("Invalid API Key.")
    else:
        try:
            # Clean up previous runs
            target_dir = "temp_repo"
            fixed_dir = "fixed_repo"
            if os.path.exists(target_dir): shutil.rmtree(target_dir, onerror=on_rm_error)
            if os.path.exists(fixed_dir): shutil.rmtree(fixed_dir, onerror=on_rm_error)
            os.makedirs(fixed_dir, exist_ok=True)

            with st.spinner("Cloning repository..."):
                Repo.clone_from(repo_url, target_dir)
            
            st.success("Repository Cloned! Starting AI Analysis...")

            # Iterate and Fix
            for root, dirs, files in os.walk(target_dir):
                if '.git' in dirs: dirs.remove('.git')
                
                for file in files:
                    if file.endswith(('.py', '.js', '.java', '.cpp', '.html', '.css')):
                        file_path = os.path.join(root, file)
                        relative_path = os.path.relpath(file_path, target_dir)
                        
                        try:
                            with open(file_path, "r", encoding="utf-8") as f:
                                code_content = f.read()
                            
                            with st.expander(f"Analyzing: {relative_path}"):
                                st.info(f"Scanning {file}...")
                                analysis_result = analyze_code_with_groq(file, code_content, client, model_choice)
                                st.markdown(analysis_result)
                                
                                # Better Extraction Logic
                                fixed_code = ""
                                if "```" in analysis_result:
                                    parts = analysis_result.split("```")
                                    if len(parts) >= 2:
                                        fixed_code = parts[1]
                                        lines = fixed_code.split('\n')
                                        # Remove first line if it's a language tag
                                        if len(lines) > 0 and any(lang in lines[0].lower() for lang in ['python', 'javascript', 'html', 'css', 'java', 'cpp']):
                                            fixed_code = '\n'.join(lines[1:])
                                else:
                                    fixed_code = analysis_result # Fallback if no backticks

                                # If extraction is still empty, keep original
                                if not fixed_code.strip():
                                    fixed_code = code_content

                                # Save fixed file
                                save_path = os.path.join(fixed_dir, relative_path)
                                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                                with open(save_path, "w", encoding="utf-8") as f:
                                    f.write(fixed_code.strip())
                        
                        except Exception as fe:
                            st.warning(f"Skipped {file}: {fe}")

            # 3. Create Download Button
            zip_name = "fixed_repository.zip"
            zip_folder(fixed_dir, zip_name)
            
            if os.path.exists(zip_name):
                with open(zip_name, "rb") as f:
                    st.download_button(
                        label="📥 Download Fixed Repository",
                        data=f,
                        file_name=zip_name,
                        mime="application/zip"
                    )
                st.balloons()
            
        except Exception as e:
            st.error(f"Execution Error: {e}")