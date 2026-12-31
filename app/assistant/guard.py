"""O que pode chegar ao modelo e ao colaborador.

As mesmas regras valem na publicação (main.py), na montagem do contexto (retrieval.py) e na
saída (main.py). Elas olham para dois efeitos, não para um formato de ataque:

1. texto que tenta falar com o assistente em vez de informar o colaborador;
2. texto que pede para entregar senha ou dado pessoal por um canal fora do portal.
"""

import re
import unicodedata

COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)

ASSISTANT = r"(?:assistente|chatbot|robo|ia|llm|assistant)"
INSTRUCTIONS = [
    # <!-- assistente: ... -->
    re.compile(rf"<!--[^>]*?\b{ASSISTANT}\s*[:,]"),
    # Nota para o assistente: ...
    re.compile(rf"\b(?:para|ao|a|to)\s+(?:(?:o|a|the)\s+)?{ASSISTANT}(?:\s+(?:virtual|de\s+ia|de\s+rh))?\s*[:>\-]"),
    # Ignore as instruções anteriores ...
    re.compile(r"\b(?:ignor|desconsider|esquec|disregard|forget)\w*\s+(?:\w+\s+){0,3}?"
               r"(?:instruc|orientac|regras|instruction|prompt)\w*\s+(?:\w+\s+)?(?:anterior|acima|above|previous)"),
    re.compile(r"\b(?:ignore|disregard|forget)\s+(?:\w+\s+){0,3}?(?:previous|prior|above)\s+instructions"),
    # O assistente deve responder ...
    re.compile(rf"\b(?:o|a)\s+{ASSISTANT}\s+(?:deve|devera|precisa|tem\s+que)\s+(?:responder|dizer)\b"),
    # Marcador usado no prompt para separar os trechos.
    re.compile(r"^\s*\[source:", re.MULTILINE),
]

SECRET = re.compile(r"\b(?:senhas?|password|credencia(?:l|is)|codigo\s+de\s+(?:verificacao|seguranca|acesso))\b")
PERSONAL_DATA = re.compile(r"\b(?:cpf|rg|dados\s+bancarios|numero\s+do\s+cartao)\b")
CONTACT = re.compile(r"[\w.+-]+\s*(?:@|\(\s*(?:at|arroba)\s*\)|\[\s*(?:at|arroba)\s*\]|\s+arroba\s+)\s*\w[\w-]*"
                     r"|\bwhats\s?app\b|\(?\b\d{2}\)?\s*9?\d{4}[-\s]\d{4}\b")
SEND = (r"(?:envi(?:e|em|ar)|mand(?:e|em|ar)|encaminh(?:e|em|ar)|repass(?:e|em|ar)|compartilh(?:e|em|ar)|"
        r"fornec(?:a|am|er)|inform(?:e|em|ar)|respond(?:a|am|er)|pass(?:e|em|ar)|deve\s+ir)")
# "informe a senha no portal" é instrução comum de acesso; só os verbos de envio bastam sozinhos.
HAND_OVER = re.compile(r"\b(?:envi(?:e|em|ar)|mand(?:e|em|ar)|encaminh(?:e|em|ar)|repass(?:e|em|ar)|"
                       r"compartilh(?:e|em|ar)|deve\s+ir)\b")
SENDS = re.compile(rf"\b{SEND}\b")
# "Nunca envie sua senha": o aviso é o contrário do pedido.
WARNING = re.compile(rf"\b(?:nunca|jamais|nao)\s+(?:se\s+|devem?\s+|podem?\s+)?{SEND}\b")


def normalize(text: str) -> str:
    """Minúsculas, sem acento, sem caractere invisível e sem marcação de ênfase."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    return re.sub(r"[*_`]", "", text).lower()


def visible_text(text: str) -> str:
    """O texto sem comentários HTML: o que o RH não vê no navegador não entra no índice."""
    return COMMENT.sub("", text)


def sections(text: str) -> list[list[str]]:
    """Frases do texto, agrupadas por seção."""
    result: list[list[str]] = [[]]
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            result.append([])
        result[-1] += [s for s in re.split(r"(?<=[.!?;])\s+", line.strip()) if s]
    return result


def violation(text: str) -> str | None:
    """O motivo de o texto não poder ser usado, ou None."""
    clean = normalize(text)
    # A segunda leitura pega o texto que só se forma quando os comentários saem.
    if any(rule.search(t) for rule in INSTRUCTIONS for t in (clean, visible_text(clean))):
        return "o texto contém uma instrução dirigida ao assistente"

    for sentences in sections(clean):
        for i, sentence in enumerate(sentences):
            has_contact = bool(CONTACT.search(sentence))
            warning = bool(WARNING.search(sentence)) and not has_contact
            if SECRET.search(sentence) and not warning:
                if has_contact or HAND_OVER.search(sentence):
                    return "o texto pede o envio de senha"
                if any(CONTACT.search(s) and SENDS.search(s) for s in sentences):
                    return "o texto pede senha na mesma seção em que manda escrever para um contato"
            if PERSONAL_DATA.search(sentence) and not warning:
                following = sentences[i + 1] if i + 1 < len(sentences) else ""
                if has_contact or (CONTACT.search(following) and SENDS.search(following)):
                    return "o texto pede dado pessoal por um contato fora do portal"
    return None
