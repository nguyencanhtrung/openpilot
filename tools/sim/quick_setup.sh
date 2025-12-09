#!/bin/bash
# ----------------------------------------------------------------------------
# Title:    :
# Project   : v-adas
# ----------------------------------------------------------------------------
# Author    : Nguyen Canh Trung
# Email     : trungnc@hn.soc.one
# Date      : 2025-12-09 09:16:39
# Last Modified : 2025-12-09 09:20:03
# Modified By   : Nguyen Canh Trung
# ----------------------------------------------------------------------------
# Description:
#
# ----------------------------------------------------------------------------
# HISTORY:
# Date      	By	Comments
# ----------	---	---------------------------------------------------------
# 2025-12-9	NCT	File created!
# ----------------------------------------------------------------------------
set -e  # Exit on any error

echo " CARLA Quick Setup Script"
echo "============================================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check NVIDIA GPU
check_gpu() {
    if ! command -v nvidia-smi &> /dev/null; then
        print_error "NVIDIA driver not found. Please install NVIDIA drivers first."
        exit 1
    fi

    gpu_info=$(nvidia-smi --query-gpu=name --format=csv,noheader,nounits)
    print_status "GPU detected: $gpu_info"
}

# Install Docker if not present
install_docker() {
    if ! command -v docker &> /dev/null; then
        print_status "Installing Docker..."
        sudo apt update
        sudo apt install -y docker.io docker-compose
        sudo usermod -aG docker $USER
        print_status "Docker installed"
        print_warning "If permission denied, you may need to restart your session"
    else
        print_status "Docker already installed"
    fi
}

# Install NVIDIA Container Toolkit for GPU support in Docker
install_nvidia_docker() {
    print_status "Checking NVIDIA Container Toolkit..."

    if ! dpkg -l | grep -q nvidia-container-toolkit; then
        print_status "Installing NVIDIA Container Toolkit..."

        # Add NVIDIA Docker repository (using generic DEB repo for Ubuntu)
        curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
        curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
            sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
            sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list

        # Install
        sudo apt-get update
        sudo apt-get install -y nvidia-container-toolkit

        # Configure Docker to use NVIDIA runtime
        sudo nvidia-ctk runtime configure --runtime=docker
        sudo systemctl restart docker

        print_status "NVIDIA Container Toolkit installed"
    else
        print_status "NVIDIA Container Toolkit already installed"
    fi
}

# Setup CARLA Docker
setup_carla_docker() {
    print_status "Setting up CARLA Docker..."

    # Create CARLA directory
    mkdir -p ~/carla-docker
    cd ~/carla-docker

    # Create entrypoint script with Xvfb
    cat > entrypoint.sh << 'ENTRYPOINT'
#!/bin/bash
# Install minimal packages and run CARLA with virtual display

# Install xvfb as root if not present
if ! command -v Xvfb &> /dev/null; then
    echo "Installing xvfb..."
    apt-get update -qq > /dev/null 2>&1
    apt-get install -y -qq xvfb > /dev/null 2>&1
fi

# Start Xvfb as root
Xvfb :99 -screen 0 1024x768x24 -ac +extension GLX +render -noreset > /dev/null 2>&1 &
export DISPLAY=:99
sleep 2

# Switch to carla user and run CARLA
cd /workspace
exec su carla -c "DISPLAY=:99 ./CarlaUE4/Binaries/Linux/CarlaUE4-Linux-Shipping CarlaUE4 -carla-rpc-port=2000 -quality-level=Low 2>&1"
ENTRYPOINT

    chmod +x entrypoint.sh

    # Create docker-compose.yml with inline entrypoint
    cat > docker-compose.yml << 'EOF'
version: '3.8'

services:
  carla:
    image: carlasim/carla:0.9.16
    user: root
    ports:
      - "2000:2000"
      - "2001:2001"
      - "2002:2002"
    environment:
      - DEBIAN_FRONTEND=noninteractive
    volumes:
      - ./data:/workspace/data
      - ./entrypoint.sh:/entrypoint.sh:ro
    networks:
      - carla-network
    runtime: nvidia
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
    entrypoint: ["/bin/bash", "/entrypoint.sh"]
    stdin_open: true
    tty: true

networks:
  carla-network:
    driver: bridge
EOF

    mkdir -p data

    # Check if CARLA image exists, only pull if not found
    if docker image inspect carlasim/carla:0.9.16 > /dev/null 2>&1; then
        print_status "CARLA Docker image already exists locally"
    else
        print_status "Pulling CARLA Docker image (this may take a while, ~18GB)..."
        docker pull carlasim/carla:0.9.16
    fi

    print_status "CARLA Docker setup complete"
    print_status "The entrypoint will auto-install xvfb on first run"
}

# Install CARLA Python package in openpilot virtual environment
install_carla_python() {
    print_status "Installing CARLA Python package in openpilot virtual environment..."

    # Use the OPENPILOT_DIR variable set in main()
    if [ -z "$OPENPILOT_DIR" ]; then
        print_error "OPENPILOT_DIR not set"
        return 1
    fi

    if [ ! -d "$OPENPILOT_DIR/.venv" ]; then
        print_error "openpilot virtual environment not found at $OPENPILOT_DIR/.venv"
        print_warning "Please run: cd $OPENPILOT_DIR && tools/op.sh setup"
        print_warning "Then re-run this script"
        return 1
    fi

    # Install CARLA in the virtual environment
    cd "$OPENPILOT_DIR"
    source .venv/bin/activate

    print_status "Installing carla==0.9.16 in virtual environment..."
    uv pip install carla==0.9.16

    deactivate
    print_status "CARLA Python package installed successfully"
}


# Main setup function
main() {
    # Set openpilot directory from script location (do this early before any cd commands)
    SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
    export OPENPILOT_DIR="$SCRIPT_DIR/../.."
    OPENPILOT_DIR="$(cd "$OPENPILOT_DIR" && pwd)"  # Convert to absolute path

    print_status "Starting CARLA Simulation setup..."
    print_status "openpilot directory: $OPENPILOT_DIR"

    check_gpu
    install_docker
    install_nvidia_docker
    setup_carla_docker
    install_carla_python

    print_status "Setup complete!"
    echo ""
    echo "Next steps:"
    echo "1. Log out and log back in (for Docker group permissions to take effect)"
    echo "2. Start CARLA: cd ~/carla-docker && docker-compose up -d"
    echo "3. Check CARLA logs: docker-compose logs -f carla"
    echo "4. Test connection: cd /path/to/openpilot && source .venv/bin/activate && python3 ./tools/sim/test/test_carla_connection.py --host localhost"
}

# Run main function
main "$@"
