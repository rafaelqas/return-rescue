"""One PDF per isolated interpreter. Apply limits before importing PDFium."""
import json
import sys

MEMORY = 384 * 1024 * 1024


def constrain():
    if sys.platform != "win32":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        return

    import ctypes as c
    from ctypes import wintypes as w

    class Basic(c.Structure):
        _fields_ = [("times", c.c_int64 * 2), ("flags", w.DWORD),
                    ("working_set", c.c_size_t * 2), ("processes", w.DWORD),
                    ("affinity", c.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD)]

    class Extended(c.Structure):
        _fields_ = [("basic", Basic), ("io", c.c_uint64 * 6), ("memory", c.c_size_t),
                    ("other", c.c_size_t * 3)]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.SetErrorMode(0x8003)
    kernel.CreateJobObjectW.restype = w.HANDLE
    job = w.HANDLE(kernel.CreateJobObjectW(None, None))
    info = Extended()
    info.basic.flags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    info.memory = MEMORY
    if (not job or not kernel.SetInformationJobObject(job, 9, c.byref(info), c.sizeof(info))
            or not kernel.AssignProcessToJobObject(job, w.HANDLE(-1))):
        raise OSError("Job limit unavailable")
    # The job handle stays open until this worker exits.


def parse(raw):
    import pypdfium2 as pdf
    result = []
    with pdf.PdfDocument(raw) as doc:
        if not 1 <= len(doc) <= 5 or pdf.raw.FPDF_GetSecurityHandlerRevision(doc) != -1:
            raise ValueError
        remaining = 16000
        for page in doc:
            text = page.get_textpage()
            if text.count_chars() > remaining:
                raise ValueError
            content = text.get_text_bounded()
            remaining -= len(content)
            if remaining < 0:
                raise ValueError
            result.append(content)
    return result


if __name__ == "__main__":
    constrain()
    try:
        result = parse(sys.stdin.buffer.read(2097153))
    except Exception:
        sys.exit(2)
    sys.stdout.buffer.write(json.dumps(result).encode("ascii"))
