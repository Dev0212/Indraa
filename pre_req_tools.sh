#!/bin/bash

TOOLS_DIR="$HOME/tools"

# Function to install a tool via git clone and set it up
install_and_setup_from_git() {
  REPO_URL=$1
  INSTALL_PATH=$2
  TOOL_NAME=$3
  SETUP_CMD=$4

  if [ ! -d "$INSTALL_PATH" ]; then
    echo "Installing $TOOL_NAME..."
    git clone "$REPO_URL" "$INSTALL_PATH"
    echo "$TOOL_NAME installed at $INSTALL_PATH"
    cd "$INSTALL_PATH"
    eval "$SETUP_CMD"
    echo "$TOOL_NAME setup completed."
  else
    echo "$TOOL_NAME already exists at $INSTALL_PATH"
  fi

  # Move the tool to the tools directory
  if [ -f "$INSTALL_PATH/$TOOL_NAME" ]; then
    mv "$INSTALL_PATH/$TOOL_NAME" "$TOOLS_DIR/"
  elif [ -d "$INSTALL_PATH" ]; then
    mv "$INSTALL_PATH" "$TOOLS_DIR/"
  fi
}

# Function to install a tool using go install
install_go_tool() {
  TOOL_URL=$1
  TOOL_NAME=$2

  if ! command -v "$TOOL_NAME" &> /dev/null; then
    echo "Installing $TOOL_NAME..."
    go install "$TOOL_URL"@latest
    echo "$TOOL_NAME installed."
  else
    echo "$TOOL_NAME is already installed."
  fi

  # Move Go-installed tools to the tools directory
  if [ -f "$HOME/go/bin/$TOOL_NAME" ]; then
    mv "$HOME/go/bin/$TOOL_NAME" "$TOOLS_DIR/"
  fi
}

# Function to install a Python package with pip3 including --break-system-packages flag
install_python_package() {
  PACKAGE_NAME=$1

  if ! pipx list | grep "$PACKAGE_NAME" > /dev/null 2>&1; then
    echo "Installing Python package $PACKAGE_NAME..."
    pip3 install --break-system-packages "$PACKAGE_NAME"
  else
    echo "Python package $PACKAGE_NAME is already installed."
  fi
}

# Create tools directory if it doesn't exist
if [ ! -d "$TOOLS_DIR" ]; then
  mkdir -p "$TOOLS_DIR"
fi

# Install system dependencies
sudo apt update
sudo apt install -y git wget curl python3 python3-pip python3-venv pipx sublist3r unzip golang-go subfinder

# # Ensure Go is installed
# if ! command -v go &> /dev/null; then
#   echo "Installing Go..."
#   wget https://go.dev/dl/go1.20.6.linux-amd64.tar.gz
#   sudo tar -C /usr/local -xzf go1.20.6.linux-amd64.tar.gz
#   echo "export PATH=\$PATH:/usr/local/go/bin" >> ~/.bashrc
#   source ~/.bashrc
#   echo "Go installed successfully."
# else
#   echo "Go is already installed."
# fi

# # Ensure Go bin is in PATH
# export PATH=$PATH:/usr/local/go/bin

# Install Amass
AMASS_VERSION="v3.23.3"
AMASS_URL="https://github.com/OWASP/Amass/releases/download/$AMASS_VERSION/amass_linux_amd64.zip"
echo "Installing Amass..."
wget $AMASS_URL -O amass.zip
unzip amass.zip
mv amass_Linux_amd64 amass
mv amass "$TOOLS_DIR/"
rm amass.zip
echo "Amass installed successfully."

# Install Subdominator
SUBDOMINATOR_URL="https://github.com/Stratus-Security/Subdominator/releases/latest/download/Subdominator"
echo "Installing Subdominator..."
wget $SUBDOMINATOR_URL -O "$TOOLS_DIR/Subdominator"
chmod +x "$TOOLS_DIR/Subdominator"
echo "Subdominator installed successfully."

# JSA
install_and_setup_from_git "https://github.com/w9w/JSA.git" "$HOME/JSA" "JSA" "pip3 install -r requirements.txt --break-system-packages"

# JSFinder
install_and_setup_from_git "https://github.com/Threezh1/JSFinder.git" "$HOME/JSFinder" "JSFinder" ""

# SecretFinder
install_and_setup_from_git "https://github.com/m4ll0k/SecretFinder.git" "$HOME/SecretFinder" "SecretFinder" "pip3 install -r requirements.txt --break-system-packages"

# dnsvalidator
install_and_setup_from_git "https://github.com/vortexau/dnsvalidator.git" "$HOME/dnsvalidator" "dnsvalidator" "pip3 install -r requirements.txt --break-system-packages" "python3 setup.py install"

# waymore
pip3 install waymore --break-system-packages

# Install Go-based tools
install_go_tool "github.com/tomnomnom/anew" "anew"
install_go_tool "github.com/hahwul/dalfox/v2" "dalfox"
install_go_tool "github.com/lc/gau/v2/cmd/gau" "gau"
install_go_tool "github.com/tomnomnom/gf" "gf"   ##patterns are remaining
install_go_tool "github.com/hakluke/hakrawler" "hakrawler"
install_go_tool "github.com/projectdiscovery/katana/cmd/katana" "katana"
install_go_tool "github.com/projectdiscovery/nuclei/v3/cmd/nuclei" "nuclei" ##templates installation is remaining
install_go_tool "github.com/projectdiscovery/shuffledns/cmd/shuffledns" "shuffledns"
install_go_tool "github.com/tomnomnom/waybackurls" "waybackurls"
install_go_tool "github.com/projectdiscovery/subfinder" "subfinder"
install_go_tool "github.com/projectdiscovery/httpx" "httpx"
install_go_tool "github.com/KathanP19/Gxss" "Gxss"

# uro
install_and_setup_from_git "https://github.com/s0md3v/uro.git" "$HOME/uro" "uro" "pip3 install . --break-system-packages" #####check this one out 

# Ensure sublist3r is installed
if ! command -v sublist3r &> /dev/null; then
  sudo apt install sublist3r
else
  echo "sublist3r is already installed."
fi

# Print success message
echo "All tools have been installed and set up successfully in $TOOLS_DIR!"
