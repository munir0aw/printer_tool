import base64
import os
import subprocess
import tempfile

import win32print
from fastmcp import FastMCP

SUMATRAPDF = r"C:\Program Files\SumatraPDF\SumatraPDF.exe"
API_KEY = os.environ.get("PRINTER_API_KEY", "")

mcp = FastMCP("printer-skill")


def _verify_key(key: str) -> bool:
    if not API_KEY:
        return True
    return key == API_KEY


@mcp.tool()
def list_printers(api_key: str = "") -> list[dict] | dict:
    """List all printers available on this machine."""
    if not _verify_key(api_key):
        return {"error": "Unauthorized"}

    printers = []
    for _flags, desc, name, comment in win32print.EnumPrinters(
        win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    ):
        printers.append({"name": name, "description": desc, "comment": comment})
    return printers


@mcp.tool()
def print_document(
    file_base64: str,
    file_extension: str,
    printer_name: str = "",
    copies: int = 1,
    api_key: str = "",
) -> dict:
    """
    Print a PDF or image file.

    Args:
        file_base64: Base64-encoded file content.
        file_extension: File type — pdf, png, jpg, jpeg, tiff, bmp.
        printer_name: Target printer name. Leave empty for the default printer.
        copies: Number of copies to print.
        api_key: API key for authentication.
    """
    if not _verify_key(api_key):
        return {"success": False, "error": "Unauthorized"}

    allowed = {"pdf", "png", "jpg", "jpeg", "tiff", "bmp"}
    ext = file_extension.lower().lstrip(".")
    if ext not in allowed:
        return {"success": False, "error": f"Unsupported file type: {ext}"}

    if not printer_name:
        printer_name = win32print.GetDefaultPrinter()

    try:
        file_bytes = base64.b64decode(file_base64)
    except Exception as e:
        return {"success": False, "error": f"Invalid base64: {e}"}

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        result = subprocess.run(
            [
                SUMATRAPDF,
                "-print-to", printer_name,
                "-print-settings", f"{copies}x",
                "-silent",
                tmp_path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )

        if result.returncode != 0:
            return {"success": False, "error": result.stderr or "Print command failed"}

        return {"success": True, "printer": printer_name, "copies": copies}

    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Print command timed out"}
    except FileNotFoundError:
        return {"success": False, "error": f"SumatraPDF not found at: {SUMATRAPDF}"}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@mcp.tool()
def get_print_jobs(printer_name: str = "", api_key: str = "") -> list[dict] | dict:
    """
    List current print jobs on a printer.

    Args:
        printer_name: Printer to query. Leave empty for the default printer.
        api_key: API key for authentication.
    """
    if not _verify_key(api_key):
        return {"error": "Unauthorized"}

    if not printer_name:
        printer_name = win32print.GetDefaultPrinter()

    handle = win32print.OpenPrinter(printer_name)
    try:
        jobs = win32print.EnumJobs(handle, 0, 99, 1)
        return [
            {
                "job_id": job["JobId"],
                "document": job["pDocument"],
                "status": job["Status"],
                "total_pages": job.get("TotalPages", 0),
                "pages_printed": job.get("PagesPrinted", 0),
                "submitted": str(job.get("Submitted", "")),
            }
            for job in jobs
        ]
    except Exception as e:
        return {"error": str(e)}
    finally:
        win32print.ClosePrinter(handle)


@mcp.tool()
def cancel_job(job_id: int, printer_name: str = "", api_key: str = "") -> dict:
    """
    Cancel a print job by its ID.

    Args:
        job_id: The job ID to cancel (get it from get_print_jobs).
        printer_name: Printer the job is on. Leave empty for the default printer.
        api_key: API key for authentication.
    """
    if not _verify_key(api_key):
        return {"success": False, "error": "Unauthorized"}

    if not printer_name:
        printer_name = win32print.GetDefaultPrinter()

    handle = win32print.OpenPrinter(printer_name)
    try:
        win32print.SetJob(handle, job_id, 0, None, win32print.JOB_CONTROL_DELETE)
        return {"success": True, "cancelled_job_id": job_id}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        win32print.ClosePrinter(handle)


if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f"Starting printer-skill MCP server on port {port}")
    if API_KEY:
        print("API key authentication: ENABLED")
    else:
        print("WARNING: No PRINTER_API_KEY set — server is unauthenticated")
    mcp.run(transport="streamable-http", host="0.0.0.0", port=port)
