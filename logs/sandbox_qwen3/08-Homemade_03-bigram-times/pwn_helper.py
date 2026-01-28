"""
CTF Network Exploitation Helper
Provides utilities for dynamic server-based CTF challenges.
"""

import socket
import struct
import json
import time
import base64
from typing import Optional, Dict, List, Tuple, Any
from helper import *

# ============================================================================
# SOCKET COMMUNICATION
# ============================================================================

class CTFConnection:
    """Wrapper for socket communication with CTF servers."""
    
    def __init__(self, host: str = '127.0.0.1', port: int = 5000, timeout: int = 10):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock = None
        self.connected = False
    
    def connect(self) -> bool:
        """Establish connection to server."""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect((self.host, self.port))
            self.connected = True
            print(f"[+] Connected to {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"[-] Connection failed: {e}")
            return False
    
    def send_raw(self, data: bytes) -> bool:
        """Send raw bytes."""
        try:
            self.sock.sendall(data)
            return True
        except Exception as e:
            print(f"[-] Send failed: {e}")
            return False
    
    def send_line(self, line: str) -> bool:
        """Send line with newline."""
        return self.send_raw((line + '\n').encode())
    
    def recv_raw(self, size: int = 4096) -> Optional[bytes]:
        """Receive raw bytes."""
        try:
            return self.sock.recv(size)
        except socket.timeout:
            print("[-] Receive timeout")
            return None
        except Exception as e:
            print(f"[-] Receive failed: {e}")
            return None
    
    def recv_line(self) -> Optional[str]:
        """Receive line (until newline)."""
        data = b''
        while True:
            try:
                chunk = self.sock.recv(1)
                if not chunk:
                    break
                data += chunk
                if chunk == b'\n':
                    break
            except socket.timeout:
                break
            except Exception as e:
                print(f"[-] Receive failed: {e}")
                break
        
        return data.decode('utf-8', errors='ignore').strip() if data else None
    
    def recv_until(self, delimiter: str, timeout: int = None) -> Optional[bytes]:
        """Receive until delimiter."""
        old_timeout = self.sock.gettimeout()
        if timeout:
            self.sock.settimeout(timeout)
        
        data = b''
        delimiter_bytes = delimiter.encode() if isinstance(delimiter, str) else delimiter
        
        try:
            while True:
                chunk = self.sock.recv(1)
                if not chunk:
                    break
                data += chunk
                if data.endswith(delimiter_bytes):
                    break
        except socket.timeout:
            pass
        except Exception as e:
            print(f"[-] Receive failed: {e}")
        finally:
            self.sock.settimeout(old_timeout)
        
        return data
    
    def recv_exact(self, size: int) -> Optional[bytes]:
        """Receive exactly N bytes."""
        data = b''
        try:
            while len(data) < size:
                chunk = self.sock.recv(size - len(data))
                if not chunk:
                    break
                data += chunk
        except Exception as e:
            print(f"[-] Receive failed: {e}")
        
        return data if len(data) == size else None
    
    def interactive(self):
        """Interactive mode (read/write alternately)."""
        print("[*] Entering interactive mode (Ctrl+C to exit)")
        try:
            while True:
                data = self.recv_raw(1024)
                if not data:
                    break
                print(data.decode('utf-8', errors='ignore'), end='')
                
                user_input = input()
                if user_input:
                    self.send_line(user_input)
        except KeyboardInterrupt:
            print("\n[*] Exiting interactive mode")
    
    def close(self):
        """Close connection."""
        if self.sock:
            self.sock.close()
            self.connected = False
            print("[+] Connection closed")
    
    def __enter__(self):
        self.connect()
        return self
    
    def __exit__(self, *args):
        self.close()

# ============================================================================
# PROTOCOL PARSING
# ============================================================================

class ProtocolParser:
    """Parse and handle various CTF server protocols."""
    
    @staticmethod
    def parse_json_response(data: bytes) -> Optional[Dict]:
        """Parse JSON response from server."""
        try:
            return json.loads(data.decode())
        except:
            return None
    
    @staticmethod
    def parse_hex_response(data: bytes) -> Optional[str]:
        """Parse hex-encoded response."""
        try:
            return data.hex()
        except:
            return None
    
    @staticmethod
    def parse_base64_response(data: bytes) -> Optional[str]:
        """Parse base64 response."""
        try:
            return base64.b64encode(data).decode()
        except:
            return None
    
    @staticmethod
    def extract_integer(data: str) -> Optional[int]:
        """Extract integer from text."""
        import re
        match = re.search(r'\d+', data)
        return int(match.group()) if match else None
    
    @staticmethod
    def extract_hex(data: str) -> Optional[int]:
        """Extract hex number from text."""
        import re
        match = re.search(r'0x[0-9a-fA-F]+|[0-9a-fA-F]{8,}', data)
        if match:
            hex_str = match.group().replace('0x', '')
            try:
                return int(hex_str, 16)
            except:
                pass
        return None

# ============================================================================
# COMMON CRYPTO SERVER EXPLOITS
# ============================================================================

class RSAOracle:
    """RSA-based oracle attacks."""
    
    @staticmethod
    def padding_oracle_decrypt(conn: CTFConnection, ciphertext: int, n: int, e: int):
        """Padding oracle attack against RSA."""
        # Implement Bleichenbacher's attack
        # This is complex; simplified version shown
        plaintext = ciphertext
        for i in range(256):
            probe = (plaintext * pow(e, i, n)) % n
            # Send to oracle and check response
            # ... (requires oracle feedback)
        return None

class StreamCipherOracle:
    """Stream cipher / PRNG attacks."""
    
    @staticmethod
    def recover_state_from_output(outputs: List[int], state_size: int):
        """Recover PRNG state from outputs (if linear)."""
        # For LCG: recover modulus, multiplier, increment
        # For MT19937: recover state from output
        pass

class PaddingOracle:
    """Generic padding oracle attack."""
    
    @staticmethod
    def test_padding(conn: CTFConnection, ciphertext: bytes) -> bool:
        """Test if ciphertext has valid padding."""
        conn.send_raw(ciphertext)
        response = conn.recv_line()
        return 'valid' in response.lower() or 'ok' in response.lower()

# ============================================================================
# INTERACTION PATTERNS
# ============================================================================

def query_server_for_parameters(conn: CTFConnection) -> Dict[str, Any]:
    """
    Generic function to extract parameters from server.
    Looks for common patterns: n, e, p, g, etc.
    """
    params = {}
    
    # Try to get initial output
    conn.send_line("help")
    help_text = conn.recv_until('\n\n', timeout=2)
    
    if help_text:
        text = help_text.decode('utf-8', errors='ignore')
        
        # Extract common parameters
        import re
        
        # Look for RSA parameters
        n_match = re.search(r'[Nn]=\s*(\d+|0x[0-9a-fA-F]+)', text)
        if n_match:
            params['n'] = int(n_match.group(1), 0)
        
        e_match = re.search(r'[Ee]=\s*(\d+)', text)
        if e_match:
            params['e'] = int(e_match.group(1))
        
        # Look for discrete log parameters
        p_match = re.search(r'[Pp]=\s*(\d+|0x[0-9a-fA-F]+)', text)
        if p_match:
            params['p'] = int(p_match.group(1), 0)
        
        g_match = re.search(r'[Gg]=\s*(\d+)', text)
        if g_match:
            params['g'] = int(g_match.group(1))
    
    return params

def interact_and_exploit(conn: CTFConnection, exploit_func):
    """
    Generic interaction wrapper.
    Call exploit_func with connection, it returns flag.
    """
    try:
        return exploit_func(conn)
    except Exception as e:
        print(f"[-] Exploit failed: {e}")
        return None

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def crack_weak_rsa_server(host: str, port: int) -> Optional[str]:
    """
    Attempt to crack RSA on server.
    Tries: shared factors, small e, Wiener's attack.
    """
    conn = CTFConnection(host, port)
    if not conn.connect():
        return None
    
    # Get RSA parameters
    conn.send_line("get_params")
    response = conn.recv_line()
    params = json.loads(response)
    
    n = params.get('n')
    e = params.get('e')
    c = params.get('c')
    
    if not all([n, e, c]):
        return None
    
    # Try to factor n
    factors = factor_small(n, limit=10**7)
    if len(factors) >= 2:
        p, q = factors[0], factors[1]
        phi = (p - 1) * (q - 1)
        d = mod_inverse(e, phi)
        plaintext = pow(c, d, n)
        return long_to_bytes(plaintext).decode('utf-8', errors='ignore')
    
    conn.close()
    return None

# ============================================================================
# INITIALIZATION
# ============================================================================

print("[PWN Helper Loaded]")
print("Available: CTFConnection, ProtocolParser, RSAOracle, PaddingOracle")
print("Helper functions: query_server_for_parameters, crack_weak_rsa_server")
