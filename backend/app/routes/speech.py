"""HTTP routes: speech-to-text and utterance understanding."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from .. import config
from ..models import NumbersIn, SpeakIn, UnderstandIn
from ..services import sarvam
from ..services.billing import inventory_rows, store
from ..services.nebius import ai_understand
from ..telugu import find_numbers, tokenize
from ..understand import parse_local, resolve, unknown

router = APIRouter(prefix="/api", tags=["speech"])

STT_MAX_AUDIO_BYTES = 4 * 1024 * 1024


@router.post("/transcribe")
async def transcribe(request: Request):
    """Telugu audio to transcript; the text then flows into /api/understand."""
    if not config.STT_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="సర్వర్ వాయిస్ సెటప్ చేయలేదు. టైప్ చేయండి లేదా బ్రౌజర్ వాయిస్ వాడండి.",
        )
    content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if not content_type.startswith("audio/"):
        raise HTTPException(status_code=415, detail="ఆడియో ఫైల్ కావాలి")
    audio = await request.body()
    if len(audio) < 1024:
        raise HTTPException(status_code=422, detail="ఆడియో చాలా చిన్నది")
    if len(audio) > STT_MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="ఆడియో చాలా పెద్దది")

    current = store()
    keyterms = sarvam.keyterms_for(current.list_items(), current.list_customers())
    result = await run_in_threadpool(sarvam.transcribe, audio, content_type, keyterms)
    if result is None:
        raise HTTPException(status_code=502, detail="వాయిస్ గుర్తించలేకపోయాం. మళ్లీ ప్రయత్నించండి.")
    return result


@router.post("/speak")
async def speak(payload: SpeakIn):
    """Return a Sarvam Bulbul WAV reply; never expose the subscription key."""
    text = payload.text.strip()
    if not text or len(text) > 2500:
        raise HTTPException(status_code=422, detail="వాయిస్ వచనం 1 నుంచి 2500 అక్షరాల్లో ఉండాలి")
    if not config.TTS_ENABLED:
        raise HTTPException(status_code=503, detail="Sarvam వాయిస్ సమాధానాలు సెటప్ చేయలేదు")
    audio = await run_in_threadpool(sarvam.synthesize, text)
    if audio is None:
        raise HTTPException(status_code=502, detail="వాయిస్ సమాధానం ప్లే చేయలేకపోయాం")
    return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.post("/understand")
def understand(payload: UnderstandIn):
    transcript = payload.transcript.strip()
    if len(transcript) < 2:
        raise HTTPException(status_code=422, detail="మాట చాలా చిన్నది")
    current = store()
    items = current.list_items()
    customers = current.list_customers()

    result = ai_understand(transcript, items, customers) if config.AI_ENABLED else None
    if result is None:
        result = parse_local(transcript, items, customers)
    if result["intent"] == "stock_query" and result.get("stockQuery") not in {"current", "sold", "out_of_stock"}:
        result = parse_local(transcript, items, customers)
    if (
        result["intent"] in {"stock_query", "stock_recount"}
        and result.get("stockQuery") != "out_of_stock"
        and len(result.get("items", [])) != 1
    ):
        result = unknown("ambiguous-stock-item")
    if result["intent"] in {"stock_query", "stock_recount"}:
        items = inventory_rows(items, current.list_invoices())
    return resolve(result, items, customers, transcript)


@router.post("/numbers")
def extract_numbers(payload: NumbersIn):
    """Extract spoken Telugu/English numbers for inline price and tax entry."""
    transcript = payload.transcript.strip()
    if len(transcript) > 300:
        raise HTTPException(status_code=422, detail="వాక్యం చాలా పెద్దది")
    return {"numbers": find_numbers(tokenize(transcript))}
