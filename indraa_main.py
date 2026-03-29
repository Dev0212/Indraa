import subprocess
import os
from multiprocessing import Pool, cpu_count
import re
import concurrent.futures
import subprocess
import time
import psutil # type: ignore
from threading import Lock
import json

output_lock = Lock()
# Function definitions (including the ones we discussed earlier)

# Function to get URL input from user
def get_url_input():
    return input("Enter URL: ").strip()

# Function to get parent folder path from user or default to current directory
def get_parent_folder():
    parent_folder = input("Enter parent folder path (leave blank to use current directory): ").strip()
    return os.getcwd() if parent_folder == "" else parent_folder

# Function to check if a valid resolvers file is provided
def get_valid_resolvers_file(folder_path):
    valid_resolvers_file = input("Enter path to valid resolvers file (leave blank to clone and validate resolvers): ").strip()
    
    if valid_resolvers_file == "":
        # If no valid resolvers file provided, clone and validate resolvers
        resolvers_folder = os.path.join(folder_path, "resolvers")
        os.makedirs(resolvers_folder, exist_ok=True)
        
        try:
            # Clone resolvers Git repository
            run_command(f"git clone https://github.com/trickest/resolvers.git {resolvers_folder}", os.path.join(folder_path, "checkpoint_clone_resolvers"))
            
            # Validate resolvers using dnsvalidator
            valid_resolvers_output_file = os.path.join(folder_path, "valid_resolvers.txt")
            run_command(f"dnsvalidator -tL {resolvers_folder}/resolvers.txt -threads 20 -o {valid_resolvers_output_file}", os.path.join(folder_path, "checkpoint_dnsvalidator"))
            
            return valid_resolvers_output_file
        except subprocess.CalledProcessError as e:
            print(f"Error while cloning or validating resolvers: {e}")
            return None
    else:
        return valid_resolvers_file


def load_checkpoints():
    """Load checkpoint data from a JSON file, handling empty and corrupted files gracefully."""
    if os.path.exists(CHECKPOINT_FILE):
        try:
            with open(CHECKPOINT_FILE, "r") as f:
                content = f.read().strip()  # ✅ Remove unnecessary spaces/newlines
                if not content:  # ✅ Handle empty file case
                    print("[DEBUG] Checkpoints file is empty. Resetting to an empty dictionary.")
                    return {}
                return json.loads(content)  # ✅ Safe JSON parsing
        except (json.JSONDecodeError, OSError) as e:
            print(f"[ERROR] Checkpoints file is corrupted or unreadable ({e}). Resetting...")
            return {}  # ✅ Return an empty dictionary instead of failing
    return {}  # ✅ If file doesn't exist, return an empty dictionary





def mark_checkpoint(step_name, status="processed", error_message=None):
    """Mark a step as completed or failed in the checkpoint file."""
    checkpoints = load_checkpoints()  # Load existing checkpoints

    if not isinstance(checkpoints, dict):  # Ensure it's a dictionary
        checkpoints = {}

    # Update or add new step
    checkpoints[step_name] = {
        "status": status,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "error": error_message
    }

    with open(CHECKPOINT_FILE, "w") as f:
        json.dump(checkpoints, f, indent=4)

    print(f"[DEBUG] Marked '{step_name}' as {status}.")

def is_checkpoint_done(step_name):
    """Check if a step is already completed (processed)."""
    checkpoints = load_checkpoints()

    if isinstance(checkpoints, dict):  # Ensure it's a dictionary
        return checkpoints.get(step_name, {}).get("status") == "processed"
    
    print(f"[DEBUG] Step '{step_name}' is NOT done.")
    return False

def save_checkpoints(new_checkpoints, overwrite=False):
    """Save checkpoint data to a JSON file.

    - If `overwrite=True`, it **removes old checkpoints** and saves only the new ones.
    - Otherwise, it merges `new_checkpoints` with existing data.
    """
    if overwrite:
        print("[DEBUG] Overwriting old checkpoints...")
        checkpoints_to_save = new_checkpoints  # ✅ Replace all old data
    else:
        existing_checkpoints = load_checkpoints()
        
        if not isinstance(existing_checkpoints, dict):
            print("[DEBUG] Existing checkpoints were not a dictionary. Resetting...")
            existing_checkpoints = {}

        existing_checkpoints.update(new_checkpoints)  # ✅ Merge new checkpoints
        checkpoints_to_save = existing_checkpoints

    with open(CHECKPOINT_FILE, "w") as f:
        json.dump(checkpoints_to_save, f, indent=4)

    print("[DEBUG] Checkpoints successfully saved!")


# Function to run a command with a checkpoint
def run_command(command, step_name):
    """Execute a command with checkpoint tracking."""
    if is_checkpoint_done(step_name):
        print(f"Skipping {step_name}, already completed.")
        return

    max_attempts = 3
    attempt = 0

    while attempt < max_attempts:
        try:
            attempt += 1
            print(f"Attempt {attempt} for command: {command}")
            result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)

            # Save successful checkpoint
            mark_checkpoint(step_name)
            print(f"Command executed successfully: {command}")
            break
        except subprocess.CalledProcessError as e:
            print(f"Error executing command on attempt {attempt}: {command}")
            print(f"Error output: {e.stderr}")
            
            if attempt == max_attempts:
                print(f"Max attempts reached for command: {command}")
                mark_checkpoint(step_name, "failed", str(e.stderr))
                raise e  # Stop execution
            else:
                print(f"Retrying command: {command}")


# Function to combine files and keep unique entries
def combine_files_unique(input_files, output_file):
    seen = set()
    with open(output_file, 'w') as outfile:
        for fname in input_files:
            if os.path.exists(fname):  # Check if file exists
                with open(fname) as infile:
                    for line in infile:
                        line = line.strip()
                        if line not in seen:
                            seen.add(line)
                            outfile.write(line + '\n')
            else:
                print(f"Warning: Input file {fname} does not exist.")

# Function to divide a file into chunks
def divide_chunks(input_file, chunk_size, output_file_prefix):
    try:
        if not is_checkpoint_done("chunk_division"):
            with open(input_file, 'r') as f:
                lines = f.readlines()

            chunks = [lines[i:i + chunk_size] for i in range(0, len(lines), chunk_size)]

            for i, chunk in enumerate(chunks):
                chunk_file = f"{output_file_prefix}_{i}.txt"
                with open(chunk_file, 'w') as f:
                    f.writelines(chunk)

            mark_checkpoint("chunk_division")
    except Exception as e:
        print(f"Error occurred during chunk division: {e}")
        mark_checkpoint("chunk_division", status="failed", error_message=str(e))

def run_katana(url):
    try:
        if not is_checkpoint_done("katana_scan"):
            cmd = f"~/indraa/tools/katana -u {url} -d 5 -o {katana_output_file}"
            subprocess.run(cmd, shell=True, check=True)
            mark_checkpoint("katana_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing katana: {e}")
        mark_checkpoint("katana_scan", status="failed", error_message=str(e))

def run_katana_batch(urls):
    try:
        if not is_checkpoint_done("katana_batch_scan"):
            url_list = ','.join(urls)
            cmd = f"~/indraa/tools/katana -u {url_list} -d 5 -o {katana_output_file}"
            subprocess.run(cmd, shell=True, check=True)
            mark_checkpoint("katana_batch_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing katana batch: {e}")
        mark_checkpoint("katana_batch_scan", status="failed", error_message=str(e))

def run_katana_with_resource_check(url):
    try:
        if not is_checkpoint_done("katana_resource_check"):
            while psutil.cpu_percent() > 80 or psutil.virtual_memory().percent > 80:
                time.sleep(1)
            run_katana(url)
            mark_checkpoint("katana_resource_check")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing katana with resource check: {e}")
        mark_checkpoint("katana_resource_check", status="failed", error_message=str(e))

def run_katana_with_retries(url, retries=3):
    try:
        if not is_checkpoint_done("katana_retries"):
            for attempt in range(retries):
                try:
                    run_katana(url)
                    break
                except subprocess.CalledProcessError:
                    if attempt < retries - 1:
                        time.sleep(2 ** attempt)  # Exponential backoff
                    else:
                        print(f"Failed to process {url} after {retries} attempts")
            mark_checkpoint("katana_retries")
    except Exception as e:
        print(f"Error occurred during katana retries: {e}")
        mark_checkpoint("katana_retries", status="failed", error_message=str(e))

def run_katana_thread_safe(url):
    try:
        if not is_checkpoint_done("katana_thread_safe"):
            cmd = f"katana -u {url} -d 5"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            with output_lock:
                with open(katana_output_file, 'a') as f:
                    f.write(result.stdout)
            mark_checkpoint("katana_thread_safe")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing katana in thread-safe mode: {e}")
        mark_checkpoint("katana_thread_safe", status="failed", error_message=str(e))

def run_katana_thread_safe_with_resource_check(url):
    try:
        if not is_checkpoint_done("katana_thread_safe_resource_check"):
            while psutil.cpu_percent() > 80 or psutil.virtual_memory().percent > 80:
                time.sleep(1)
            run_katana_thread_safe(url)
            mark_checkpoint("katana_thread_safe_resource_check")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing katana with resource check in thread-safe mode: {e}")
        mark_checkpoint("katana_thread_safe_resource_check", status="failed", error_message=str(e))

def execute_katana_on_subdomains(subdomains):
    """Execute Katana on a list of subdomains, tracking progress with checkpoints."""
    results = []

    # Load checkpoint data
    processed_subdomains = load_checkpoints()

    # ✅ Ensure processed_subdomains is ALWAYS a dictionary
    if not isinstance(processed_subdomains, dict):
        print("[DEBUG] Checkpoint data was not a dictionary. Resetting...")
        processed_subdomains = {}

    # ✅ Identify subdomains that haven't been processed yet
    remaining_subdomains = [subdomain for subdomain in subdomains if subdomain not in processed_subdomains]

    batch_size = 15  # Adjust batch size as needed
    max_workers = 3  # Number of parallel threads to run

    # ✅ Batch processing
    for i in range(0, len(remaining_subdomains), batch_size):
        batch = remaining_subdomains[i:i + batch_size]
        try:
            run_katana_batch(batch)
            for subdomain in batch:
                processed_subdomains[subdomain] = {
                    "status": "processed",
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "error": None
                }  # ✅ Store subdomain properly
            save_checkpoints(processed_subdomains)  # ✅ Save after batch processing
        except Exception as e:
            print(f"Error processing batch {batch}: {e}")

    # ✅ Parallel processing with retries
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {
            executor.submit(run_katana_thread_safe_with_resource_check, subdomain): subdomain
            for subdomain in remaining_subdomains
        }
        for future in concurrent.futures.as_completed(future_to_url):
            subdomain = future_to_url[future]
            try:
                future.result()
            except Exception as e:
                print(f"Error processing subdomain {subdomain}: {e}")
            finally:
                processed_subdomains[subdomain] = {
                    "status": "processed",
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "error": None
                }  # ✅ Store subdomain correctly
                save_checkpoints(processed_subdomains)  # ✅ Save after every subdomain

    return results


def load_subdomains(file_path):
    """Load subdomains from a file."""
    with open(file_path, 'r') as file:
        return [line.strip() for line in file if line.strip()]

def execute_nuclei_js_leaks(input_file, output_file):
    try:
        if not is_checkpoint_done("nuclei_js_leaks"):
            subprocess.run(f"~/indraa/tools/nuclei -l {input_file} -tags exposure -o {output_file}", shell=True, check=True)
            mark_checkpoint("nuclei_js_leaks")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing Nuclei for JavaScript leaks: {e}")
        mark_checkpoint("nuclei_js_leaks", status="failed", error_message=str(e))

def execute_nuclei(input_file, output_file):
    try:
        if not is_checkpoint_done("nuclei_scan"):
            subprocess.run(f"~/indraa/tools/nuclei -l {input_file} -o {output_file}", shell=True, check=True)
            mark_checkpoint("nuclei_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing Nuclei: {e}")
        mark_checkpoint("nuclei_scan", status="failed", error_message=str(e))

def execute_waymore(input_url, output_file):
    try:
        if not is_checkpoint_done("waymore_scan"):
            subprocess.run(f"waymore -i {input_url} -oU {output_file} -mode U", shell=True, check=True)
            mark_checkpoint("waymore_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing Waymore: {e}")
        mark_checkpoint("waymore_scan", status="failed", error_message=str(e))

def execute_grep_js(input_file, output_file):
    try:
        if not is_checkpoint_done("grep_js_scan"):
            subprocess.run(f"grep -o '\\b[^[:space:]]*\\.js\\b' {input_file} > {output_file}", shell=True, check=True)
            mark_checkpoint("grep_js_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing grep for JavaScript files: {e}")
        mark_checkpoint("grep_js_scan", status="failed", error_message=str(e))

def execute_gau(input_url, output_file):
    try:
        if not is_checkpoint_done("gau_scan"):
            subprocess.run(f"~/indraa/tools/gau {input_url} --o {output_file}", shell=True, check=True)
            mark_checkpoint("gau_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing Gau: {e}")
        mark_checkpoint("gau_scan", status="failed", error_message=str(e))

def execute_uro(input_file, output_file):
    try:
        if not is_checkpoint_done("uro_scan"):
            subprocess.run(f"cat {input_file} | uro >> {output_file}", shell=True, check=True)
            mark_checkpoint("uro_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing Uro: {e}")
        mark_checkpoint("uro_scan", status="failed", error_message=str(e))

def execute_gf_xss(input_file, output_file):
    try:
        if not is_checkpoint_done("gf_xss_scan"):
            subprocess.run(f"cat {input_file} | ~/indraa/tools/gf xss >> {output_file}", shell=True, check=True)
            mark_checkpoint("gf_xss_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing GF for XSS: {e}")
        mark_checkpoint("gf_xss_scan", status="failed", error_message=str(e))

def execute_gf_lfi(input_file, output_file):
    try:
        if not is_checkpoint_done("gf_lfi_scan"):
            subprocess.run(f"cat {input_file} | sed 's/=.*/=/' | ~/indraa/tools/gf lfi | ~/indraa/tools/nuclei -tags lfi >> {output_file}", shell=True, check=True)
            mark_checkpoint("gf_lfi_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing GF for LFI: {e}")
        mark_checkpoint("gf_lfi_scan", status="failed", error_message=str(e))

def execute_gxss(input_file, output_file):
    try:
        if not is_checkpoint_done("gxss_scan"):
            subprocess.run(f"cat {input_file} | ~/indraa/tools/Gxss -p VDXSS -o {output_file}", shell=True, check=True)
            mark_checkpoint("gxss_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing GXSS: {e}")
        mark_checkpoint("gxss_scan", status="failed", error_message=str(e))

def execute_hakrawler(input_file, output_tmp, output_file):
    try:
        if not is_checkpoint_done("hakrawler_scan"):
            subprocess.run(f"cat {input_file} | ~/indraa/tools/hakrawler -d 3 -subs | ~/indraa/tools/anew {output_tmp}", shell=True, check=True)
            subprocess.run(f"cat {output_tmp} | grep -i '{url}' | ~/indraa/tools/anew {output_file}", shell=True, check=True)
            mark_checkpoint("hakrawler_scan")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred while executing Hakrawler: {e}")
        mark_checkpoint("hakrawler_scan", status="failed", error_message=str(e))

def js_recon(files_txt, domain, links_file, sub_domains_file, custom_regex_file):
    try:
        checkpoints = load_checkpoints()
        last_processed_url = checkpoints.get("last_processed_url", None)

        with open(files_txt) as f:
            urls = [line.strip() for line in f]

        for url in urls:
            if last_processed_url and url <= last_processed_url:
                continue

            print(f"-------------------------Processing {url}-------------------------------")
            safe_url = f"'{url}'"

            try:
                subprocess.run(
                    f"python3 ~/indraa/tools/JSFinder/JSFinder.py -u {safe_url} --outputurl {links_file} --outputsubdomain {sub_domains_file}",
                    shell=True,
                    check=True
                )
            except subprocess.CalledProcessError as e:
                print(f"Error running JSFinder: {e}")
                continue

            try:
                subprocess.run(
                    f"echo {safe_url} | python3 ~/indraa/tools/JSA/jsa.py | ~/indraa/tools/anew {links_file}",
                    shell=True,
                    check=True
                )
            except subprocess.CalledProcessError as e:
                print(f"Error running JSA: {e}")
                continue

            mark_checkpoint("js_recon", status="in_progress", error_message=None)
            mark_checkpoint("last_processed_url", status="completed", error_message=None)
            mark_checkpoint("last_processed_url", url)

        try:
            subprocess.run(f"cat {links_file} | ~/indraa/tools/anew {links_file}", shell=True, check=True)
            subprocess.run(f"cat {sub_domains_file} | ~/indraa/tools/anew {sub_domains_file}", shell=True, check=True)

            mark_checkpoint("final_processing", status="completed", error_message=None)
        except subprocess.CalledProcessError as e:
            print(f"Error during final processing: {e}")
            mark_checkpoint("final_processing", status="failed", error_message=str(e))

    except Exception as e:
        print(f"Unexpected error: {e}")
        mark_checkpoint("js_recon", status="failed", error_message=str(e))

def execute_subdominator(subdomains_file, output_file):
    try:
        if not is_checkpoint_done(f"subdominator_{subdomains_file}"):
            subprocess.run(f"~/indraa/tools/Subdominator -l {subdomains_file} -o {output_file}", shell=True, check=True)
            mark_checkpoint(f"subdominator_{subdomains_file}")
    except subprocess.CalledProcessError as e:
        print(f"Error occurred : {e}")
        mark_checkpoint(f"subdominator_{subdomains_file}", "failed", str(e))

def filter_subdomains(input_file, url, output_file):
    try:
        if not is_checkpoint_done("subdomain_filtering"):
            valid_subdomains = []
            pattern = re.compile(rf"^(https?://)?([a-zA-Z0-9-]+\.)*{re.escape(url)}$")
            with open(input_file, "r") as infile, open(output_file, "a") as outfile:
                for subdomain in infile:
                    subdomain = subdomain.strip()
                    clean_subdomain = re.sub(r"^https?://", "", subdomain)
                    if pattern.match(clean_subdomain):
                        valid_subdomains.append(clean_subdomain)
                outfile.write("\n".join(valid_subdomains))
            mark_checkpoint("subdomain_filtering")
    except Exception as e:
        print(f"Error occurred during subdomain filtering: {e}")
        mark_checkpoint("subdomain_filtering", status="failed", error_message=str(e))


# Main script execution
if __name__ == "__main__":
    # Get URL, parent folder, and valid resolvers file from user
    url = get_url_input()
    domain = re.sub(r'^www\.', '', re.search(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9][a-z0-9-]{0,61}[a-z0-9]', url).group(0))

    parent_folder = get_parent_folder()
    
    folder_name = url.split("//")[-1].split("/")[0]
    folder_path = os.path.join(parent_folder, folder_name)
    os.makedirs(folder_path, exist_ok=True)
    
    # Prompt user to specify desired number of CPU cores to use
    desired_cpu_cores = int(input("Enter the number of CPU cores to utilize (default is maximum available): ").strip())
    if desired_cpu_cores <= 0:
        desired_cpu_cores = cpu_count()  # Use maximum available cores if user input is invalid
    
    CHECKPOINT_FILE = f"{folder_path}/checkpoints.json"
    
    valid_resolvers_file = get_valid_resolvers_file(folder_path)

    # Execute subdomain enumeration tools and combine results into subdomains.txt
    subfinder_output_file = os.path.join(folder_path, "subfinder.txt")
    if not is_checkpoint_done("subfinder_scan"):
        try:
            run_command(f"~/indraa/tools/subfinder -d {url} -o {subfinder_output_file}", "subfinder_scan")
        except subprocess.CalledProcessError:
            print("Failed to execute subfinder. Skipping...")

    sublist3r_output_file = os.path.join(folder_path, "sublist3r.txt")
    if not is_checkpoint_done("checkpoint_sublist3r_scan"):
        try:
            run_command(f"sublist3r -d {url} -o {sublist3r_output_file}", "checkpoint_sublist3r_scan")
        except subprocess.CalledProcessError:
            print("Failed to execute subfinder. Skipping...")

    amass_output_file = os.path.join(folder_path, "amass.txt")
    if not is_checkpoint_done("checkpoint_amass_scan"):
        try:
            amass_command = f"~/indraa/tools/amass/amass enum -passive -norecursive -noalts -d {url} -o {amass_output_file}"
            run_command(amass_command, "checkpoint_amass_scan")
        except subprocess.CalledProcessError:
            print("Failed to execute amass. Skipping...")

    # Add shuffledns for subdomain bruteforcing
    shuffle_output_file = os.path.join(folder_path, "shuffle_domains.txt")
    if not is_checkpoint_done("checkpoint_shuffledns"):
        try:
            run_command(f"~/indraa/tools/shuffledns -d {url} -w ~/indraa/wordlists/best-dns-wordlist.txt -r {valid_resolvers_file} -o {shuffle_output_file} --mode bruteforce", "checkpoint_shuffledns")
        except subprocess.CalledProcessError:
            print("Failed to execute Shuffle Domains. Skipping...")

    files_to_concatenate = [subfinder_output_file, sublist3r_output_file, amass_output_file, shuffle_output_file]
    files_to_concatenate = [file for file in files_to_concatenate if os.path.exists(file)]
    subdomains_output_file = os.path.join(folder_path, "subdomains.txt")
    if files_to_concatenate:
        combine_files_unique(files_to_concatenate, subdomains_output_file)
    else:
        print("No output files found for subdomain enumeration. Exiting...")
        exit(1)

    # Combine subdomains.txt with shuffledns output for httpx
    
    # Execute httpx to check for valid URLs with all flags
    httpx_output_file = os.path.join(folder_path, "httpx_all_flags.txt")
    if not is_checkpoint_done("checkpoint_httpx_all_flags"):
        try:
            run_command(f"~/indraa/tools/httpx -l {subdomains_output_file} -title -status-code -tech-detect -follow-redirects -o {httpx_output_file}", os.path.join(folder_path, "checkpoint_httpx_all_flags"))
        except subprocess.CalledProcessError:
            print("Failed to execute Shuffle httpx_all_flags Skipping...")
    
    # Create permanent_subdomains.txt containing all validated subdomains
    httpx_output = os.path.join(folder_path, "httpx_out.txt")
    if not is_checkpoint_done("checkpoint_httpx_out"):
        try:
            run_command(f"~/indraa/tools/httpx -l {subdomains_output_file} -o {httpx_output}", "checkpoint_httpx_out")
        except subprocess.CalledProcessError:
            print("Failed to execute Shuffle httpx_out Skipping...")
    
    permanent_subdomains_file = os.path.join(folder_path, "permanent_subdomains.txt")
    filter_subdomains(httpx_output, url, permanent_subdomains_file)
    
    tmp_hakrawler_out = os.path.join(folder_path, "tmp_hakrawler_out.txt")
    hakrawler_out = os.path.join(folder_path, "hakrawler_out.txt")
    execute_hakrawler(permanent_subdomains_file, tmp_hakrawler_out, hakrawler_out)
    
    #jscanner_results_file = os.path.join(folder_path, "jscanner_results_file.txt")
    links_file = os.path.join(folder_path, "links_file.txt")
    sub_domains_file = os.path.join(folder_path, "sub_domains_file.txt")
    custom_regex_file = os.path.join(folder_path, "custom_regex_file.txt")
    
    #js_recon(hakrawler_out, domain, jscanner_results_file,  links_file, sub_domains_file, custom_regex_file) 
    js_recon(hakrawler_out, domain,  links_file, sub_domains_file, custom_regex_file)
    
    
    chunk_size = 100  # Number of subdomains per chunk
    # Divide permanent_subdomains.txt into chunks for further processing
    divide_chunks(permanent_subdomains_file, chunk_size, os.path.join(folder_path, "permanent_subdomains_chunk"))


    subdominator_output_file = os.path.join(folder_path, "subdominator_output.txt")
    execute_subdominator(permanent_subdomains_file, subdominator_output_file)

    # Execute waymore to get archived URLs
    waymore_output_file = os.path.join(folder_path, "waymore.txt")
    if not is_checkpoint_done("checkpoint_waymore"):
        try:
            run_command(f"waymore -i {url} -oU {waymore_output_file} -mode U", "checkpoint_waymore")
        except subprocess.CalledProcessError:
            print("Failed to execute waymore Skipping...")
    
    # Execute gau to get URLs from Wayback Machine
    gau_output_file = os.path.join(folder_path, "gau.txt")
    if not is_checkpoint_done("checkpoint_gau"):
        try:
            run_command(f"~/indraa/tools/gau {url} --o {gau_output_file}", "checkpoint_gau")
        except subprocess.CalledProcessError:
            print("Failed to execute gau Skipping...")
    
    # Combine waymore.txt and gau.txt into archived_urls.txt (removing duplicates)
    archived_urls_file = os.path.join(folder_path, "archived_urls.txt")
    if not is_checkpoint_done("checkpoint_archived_urls"):
        try:
            run_command(f"cat {waymore_output_file} {gau_output_file} | sort -u > {archived_urls_file}", "checkpoint_archived_urls")
        except subprocess.CalledProcessError:
            print("Failed to execute archived urls Skipping...")
    
    # Use uro to remove duplicate endpoints and save to endpoints.txt
    endpoints_file = os.path.join(folder_path, "endpoints.txt")
    if not is_checkpoint_done("checkpoint_uro"):
        try:
            run_command(f"cat {archived_urls_file} | uro >> {endpoints_file}", "checkpoint_uro")
        except subprocess.CalledProcessError:
            print("Failed to execute uro Skipping...")
    
    # Use gf to find XSS vulnerabilities and save the results to XSS.txt
    xss_output_file = os.path.join(folder_path, "XSS_Ref.txt")
    
    execute_gf_xss(endpoints_file, xss_output_file)

    
    Gxss_output_file = os.path.join(folder_path, "XSS.txt")
    execute_gxss(xss_output_file, Gxss_output_file)

            
    # Use gf to find LFI vulnerabilities and save the results to LFI.txt
    lfi_output_file = os.path.join(folder_path, "LFI.txt")
    execute_gf_lfi(endpoints_file, lfi_output_file)

    
    katana_output_file = os.path.join(folder_path, "katana_output_file.txt")
    batch_size = 15  # Adjust batch size as needed
    max_workers = 3 # Number of parallel threads to run
    subdomains = load_subdomains(permanent_subdomains_file)
    execute_katana_on_subdomains(subdomains)

    # Execute grep to find JavaScript files in archived URLs
    js_archived_output_file = os.path.join(folder_path, "js_archived.txt")
    execute_grep_js(archived_urls_file, js_archived_output_file)

    # Combine the output files for JavaScript files
    js_files_output_file = os.path.join(folder_path, "js_files.txt")
    if not is_checkpoint_done("checkpoint_js_files"):
            try:
                run_command(f"cat {katana_output_file} {js_archived_output_file} | sort -u > {js_files_output_file}", "checkpoint_js_files")
            except subprocess.CalledProcessError:
                print("Failed to execute Shuffle js files Skipping...")
    
    input_nuclei = os.path.join(folder_path, "all_files.txt")
    if not is_checkpoint_done("checkpoint_all_files"):
        try:
            run_command(f"cat {katana_output_file} {js_files_output_file} {permanent_subdomains_file} {sub_domains_file} | sort -u > {input_nuclei}", "checkpoint_all_files")
        except subprocess.CalledProcessError:
                print("Failed to execute all files Skipping...")
    
    # Find secrets in JavaScript files
    
    # Use secretfinder to find secrets in JavaScript files
    js_secret_output_file = os.path.join(folder_path, "js_secret.txt")
    if not is_checkpoint_done("checkpoint_secret_finder"):
        try:
            with open(js_files_output_file) as f:
                for line in f:
                    subprocess.run(f"python3 ~/indraa/tools/SecretFinder/SecretFinder.py -i {line.strip()} -o=cli >> {js_secret_output_file}", shell=True, check=True)
            mark_checkpoint("checkpoint_secret_finder")
        except subprocess.CalledProcessError as secret_error:
            print("Error occurred while executing secretfinder command to find secrets in JavaScript files:", secret_error)
            print("Moving to the next step...")
    
    nuclei_output_file = os.path.join(folder_path, "nuclei_output.txt")
    if not is_checkpoint_done("checkpoint_nuclei"):
        try:
            run_command(f"cat {input_nuclei} | ~/indraa/tools/nuclei -silent -o {nuclei_output_file}", os.path.join(folder_path, "checkpoint_nuclei"))
        except subprocess.CalledProcessError:
            print("Failed to execute nuclei Skipping...")
    
    js_nuclei_output_file = os.path.join(folder_path, "js_leaks.txt")
    if not is_checkpoint_done("checkpoint_nuclei_js"):
        try:
            run_command(f"cat {input_nuclei} | ~/indraa/tools/nuclei -t /root/nuclei-templates/javascript/* -silent -tags Exposures -o {js_nuclei_output_file}", "checkpoint_nuclei_js")
        except subprocess.CalledProcessError:
            print("Failed to execute nuclei_js Skipping...")
        if not is_checkpoint_done("checkpoint_js_leaks"):
            try:
                run_command(f"cat {js_secret_output_file} >> {js_nuclei_output_file}", "checkpoint_js_leaks")
            except subprocess.CalledProcessError:
                print("Failed to execute js_leaks Skipping...")
    
    print(f"Output files saved in folder: {folder_path}")
    print("Script execution completed successfully.")

