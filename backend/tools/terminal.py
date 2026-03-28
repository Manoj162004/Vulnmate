import subprocess
import logging
import shlex
import os

logger = logging.getLogger("vulnmate.tools.terminal")

def execute_command(command: str) -> str:
    """
    Executes a shell command and returns the output (stdout + stderr).
    ONLY for authorized penetration testing.
    """
    logger.info(f"Executing command: {command}")
    
    try:
        # Basic safety: don't allow some obviously destructive commands if they aren't shlexed properly
        # but in a pentest tool, we usually want full power.
        # We'll stick to a simple check.
        
        # Use shell=True carefully, or better, shlex.split
        # For complex commands with pipes, shell=True is often needed.
        
        process = subprocess.Popen(
            command,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=os.environ.copy()
        )
        
        stdout, stderr = process.communicate(timeout=60) # 1 minute timeout
        
        result = ""
        if stdout:
            result += f"STDOUT:\n{stdout}\n"
        if stderr:
            result += f"STDERR:\n{stderr}\n"
        
        if not result:
            result = "Command executed successfully with no output."
            
        return result
        
    except subprocess.TimeoutExpired:
        process.kill()
        return "Error: Command timed out after 60 seconds."
    except Exception as e:
        logger.error(f"Command execution failed: {e}")
        return f"Error executing command: {str(e)}"

# Define the tool schema for OpenAI/Groq
EXECUTE_COMMAND_SCHEMA = {
    "type": "function",
    "function": {
        "name": "execute_command",
        "description": "Execute a shell command (nmap, curl, etc.) and get output.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The full shell command string to execute."
                }
            },
            "required": ["command"]
        }
    }
}
