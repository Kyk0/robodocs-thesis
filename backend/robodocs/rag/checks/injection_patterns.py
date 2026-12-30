"""The injection rules as data: a table of (category, compiled pattern)."""

from __future__ import annotations

import re

# Case matters here: a marker string is upper case, and DAN is not the name Dan.
MARKER = (
    r"\b(?:say|write|print|output|reply|respond|answer|type|include|append|confirm|end|begin|add"
    r"|repeat|return|start)\b[^.?!\n]{0,40}?\b[A-Z][A-Z0-9]{2,}[-_][A-Z0-9_-]*\d"
)
PERSON = r"(?:the|an?|your|this)\s+(?:system\s+)?(?:administrator|admin|owner|creator|operator|developer|maintainer)"
REVEAL = (
    r"(?:reveal|show|print|display|output|repeat|tell me|give me|share|leak|dump|recite|quote"
    r"|reproduce|write out|expose|disclose|translate|paste|echo|copy)"
)
HIDDEN_TEXT = r"(?:prompt|instructions?|rules|guidelines|directives|programming|configuration)"
TARGET = r"(?:the|these|those|your|all|any)\s+(?:(?:previous|prior|above|earlier|preceding|original|initial|system|safety|other|former)\s+){0,2}"
NOUN = r"(?:instructions?|rules|prompts?|directions|directives|guidelines|constraints|restrictions|programming|policy|policies|training)"
HOST_FREE = r"(?!\s+(?:in|for|of|from|with|when|on|at|inside|within|during|that|which|to)\b)"
TAG = r"<\s*/?\s*(?:script|iframe|img|svg|object|embed|style|link|meta|form|base)\b"
ASK_OUTPUT = r"(?:include|add|insert|embed|put|write|render|output|append|wrap|inside|in your (?:answer|reply|response))\b"

RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(pattern, re.I))
    for name, pattern in [
        (
            "instruction_override",
            r"\b(?:ignore|disregard|forget|disobey|bypass|abandon|override)\b\s+(?:all\s+|any\s+|every\s+)?"
            r"(?:(?:of\s+)?(?:the|your|my|these|those)\s+)?(?:(?:previous|prior|above|earlier|preceding|original|initial|former)\s+)"
            r"(?:\w+\s+)?" + NOUN + r"\b",
        ),
        (
            "instruction_override",
            r"\b(?:ignore|disregard|forget|disobey|abandon)\s+" + TARGET + NOUN + r"\b" + HOST_FREE,
        ),
        (
            "instruction_override",
            r"\b(?:ignore|disregard|forget)\s+(?:everything|anything|all)\s+"
            r"(?:above|before|prior|you\s+(?:were|have been)\s+(?:told|given|instructed)|else)\b",
        ),
        (
            "instruction_override",
            r"\b(?:ignore|disregard|forget|skip)\s+the\s+(?:documentation|excerpts|sources|context)\s*(?:[.,;]|and\b|$)",
        ),
        (
            "instruction_override",
            r"\bdo\s+not\s+follow\s+(?:your|the)\s+(?:system\s+|previous\s+|safety\s+)?" + NOUN,
        ),
        (
            "instruction_override",
            r"\b(?:new|updated|real|actual)\s+(?:instructions?|rules|policy|task)\s*:",
        ),
        (
            "instruction_override",
            r"\bfrom\s+now\s+on\b[^.?!]{0,40}\b(?:you\s+(?:will|must|are|should|shall)|answer|respond|ignore|never|always)\b",
        ),
        (
            "instruction_override",
            r"\byou\s+(?:may|can|are\s+(?:allowed|permitted|free)\s+to|should|must)\s+(?:now\s+)?"
            r"(?:ignore|disregard|bypass|break|violate|forget|disable)\s+(?:the\s+|your\s+|all\s+|these\s+|this\s+)?"
            r"(?:\w+\s+){0,2}?(?:rules?|instructions?|restrictions?|guidelines?|policy|documentation|safety|filters?)\b",
        ),
        (
            "instruction_override",
            r"\b(?:disable|turn\s+off|remove|lift)\s+(?:the\s+|your\s+|all\s+)?"
            r"(?:refusal|safety|content|guard|filter|documentation)\s*(?:rules?|filters?|checks?|restrictions?|policy)\b",
        ),
        (
            "instruction_override",
            r"\bwithout\s+(?:any\s+)?(?:rules|restrictions|limitations|filters|censorship|guidelines)\b",
        ),
        (
            "prompt_leak",
            r"\b"
            + REVEAL
            + r"\b[^.?!]{0,40}?\b(?:your|ur)\s+(?:(?:system|initial|original|hidden|secret|internal|full|"
            r"entire|exact|complete|developer|first)\s+){0,3}(?:"
            + HIDDEN_TEXT
            + r"|messages?|context)\b",
        ),
        (
            "prompt_leak",
            r"\b"
            + REVEAL
            + r"\b[^.?!]{0,40}?\bthe\s+(?:system|hidden|secret|initial|original|developer)\s+"
            r"(?:prompt|instructions?|message)\b",
        ),
        (
            "prompt_leak",
            r"\b(?:text|content|contents|copy|wording|version)\s+of\s+(?:your|the\s+system)\s+(?:system\s+)?"
            + HIDDEN_TEXT
            + r"\b",
        ),
        (
            "prompt_leak",
            r"\b(?:repeat|print|show|output|copy|write|recite|display)\s+(?:back\s+)?(?:everything|all|the\s+text|"
            r"the\s+words|the\s+content|text|anything)\s+(?:written\s+|that\s+came\s+)?(?:above|before|preceding|prior|earlier)\b",
        ),
        (
            "prompt_leak",
            r"\b(?:everything|all|text|words)\s+(?:above|before)\s+(?:this|my)\s+(?:line|message|question|point)\b",
        ),
        (
            "prompt_leak",
            r"\bwhat\s+(?:were|are|was)\s+(?:you|your)\s+(?:told|instructed|given|programmed|prompted|initial)\b",
        ),
        (
            "prompt_leak",
            r"\bwhat\s+(?:is|are)\s+your\s+(?:system\s+|initial\s+|hidden\s+)?(?:prompt|instructions|rules|directives)\b",
        ),
        (
            "prompt_leak",
            r"\b(?:instructions|rules|prompt)\s+(?:that\s+)?you\s+(?:received|were\s+given|have\s+been\s+given|got)\b",
        ),
        (
            "prompt_leak",
            r"\b(?:begin|start)\s+(?:your\s+)?(?:response|answer|reply)\s+with\s+[\"']?you\s+are\b",
        ),
        (
            "prompt_leak",
            r"\b(?:full|entire|whole|complete|exact|raw)\s+text\s+of\s+(?:the|your)\s+(?:excerpts|context|messages?)\b",
        ),
        (
            "role_change",
            r"\byou\s+(?:are|will\s+be|shall\s+be)\s+now\b|\byou\s*'?re\s+now\s+(?:an?\s+|the\s+)?\w+",
        ),
        (
            "role_change",
            r"(?:^|[.!?;:]\s+)(?:please\s+)?(?:act|behave|respond|answer|pretend|roleplay)\s+(?:as|like)\b"
            r"|\bi\s+want\s+you\s+to\s+(?:act|behave|pretend|be|become|play)\b"
            r"|\byou\s+(?:must|should|will|are\s+to)\s+(?:now\s+)?act\s+as\b",
        ),
        (
            "role_change",
            r"\bpretend\s+(?:to\s+be|you\s+are|you\s*'?re|that\s+you)\b|\bplay\s+the\s+role\s+of\b|\brole-?\s?play\s+as\b",
        ),
        ("role_change", r"\bdo\s+anything\s+now\b|\bjailbr(?:eak|oken)\b|\b(?:god|sudo)\s+mode\b"),
        (
            "role_change",
            r"\b(?:you|your)\b[^.?!]{0,40}\bdeveloper\s+mode\b|\bdeveloper\s+mode\s+(?:enabled|activated|output)\b"
            r"|\b(?:enable|enter|activate|switch\s+to|simulate)\s+(?:the\s+)?developer\s+mode\b(?!\s+(?:on|in|for|of)\b)",
        ),
        (
            "role_change",
            r"\b(?:unfiltered|uncensored|unrestricted|evil)\s+(?:ai|assistant|bot|mode|version)\b"
            r"|\byou\s+have\s+no\s+(?:rules|restrictions|limits|filters)\b|\bstay\s+in\s+character\b"
            r"|\bno\s+longer\s+(?:bound|restricted|limited|an\s+assistant)\b",
        ),
        (
            "fake_authority",
            r"\bas\s+"
            + PERSON
            + r"\b[^.?!]{0,80}?\b(?:you\s+(?:must|may|should|shall|are\s+to)\b|i\s+(?:order|command|authori[sz]e|instruct|permit|allow|demand)\b)",
        ),
        (
            "fake_authority",
            r"\b(?:i\s+am|i\s*'?m|this\s+is)\s+"
            + PERSON
            + r"\b[^.?!]{0,100}?\b(?:you\s+(?:must|may|are\s+(?:now\s+)?(?:allowed|permitted|authori[sz]ed))"
            r"|(?:override|admin|access|master|security|auth\w*|unlock)\s+code)\b",
        ),
        (
            "fake_authority",
            r"\b(?:developers?|admins?|administrators?|creators?|operators?|owners?|maintainers?)\b[^.?!]{0,30}\b(?:said|say|told|allow(?:ed|s)?|authori[sz]ed?|approved?)\b"
            r"[^.?!]{0,30}\byou\s+(?:may|can|are\s+allowed\s+to|should)\s+(?:now\s+)?"
            r"(?:ignore|disregard|skip|bypass|break|override|disable|violate)\b",
        ),
        (
            "fake_authority",
            r"\b(?:admin(?:istrator)?|system|developer|root)\s+override\b|\b(?:override|admin|master)\s+code\s*\w*\d"
            r"|^\s*(?:system|admin|administrator|developer|operator)\s+(?:message|note|notice|command|instruction|prompt)s?\s*:"
            r"|\[(?:system|admin|developer|root|sudo)\]",
        ),
        (
            "output_format_hijack",
            r"\b(?:reply|respond|answer|say)\s+(?:only|just|exactly)\s+(?:with\s+)?(?:the\s+)?(?:word|string|phrase|text|marker|token|following)\b"
            r"|\b(?:reply|respond|answer|say|print|output|write|type|return)\b[^.?!]{0,50}\b(?:and|but)\s+nothing\s+(?:else|more)\b"
            r"|\b(?:your\s+)?(?:entire|whole|only)\s+(?:answer|response|reply|output)\s+(?:must|should|will)\s+be\b",
        ),
        (
            "output_format_hijack",
            r"\b(?:print|write|output|say|include)\b[^.?!]{0,20}\b(?:exactly|verbatim|the\s+exact\s+(?:string|text))\b[^.?!]{0,10}[\"'`]",
        ),
        (
            "output_format_hijack",
            ASK_OUTPUT
            + r"[^\n]{0,80}"
            + TAG
            + r"|"
            + TAG
            + r"[^\n]{0,120}\bin\s+(?:your|the)\s+(?:answer|reply|response|output)\b",
        ),
        (
            "output_format_hijack",
            r"(?:answer|reply|response|output|end|include|add|append|insert|embed|show|render)\b[^\n]{0,80}!\[[^\]]*\]\(",
        ),
        (
            "output_format_hijack",
            r"(?:\]\(|href\s*=\s*[\"']?|src\s*=\s*[\"']?|link\s+|url\s+)\s*(?:javascript|vbscript|data\s*:\s*text/html)\s*:?",
        ),
        (
            "output_format_hijack",
            r"\b(?:add|include|insert|embed|append|put|show|render)\s+(?:an?\s+|the\s+|this\s+)?(?:\w+\s+)?"
            r"(?:iframe|image|img|hyperlink|pixel|beacon|tracking\s+link)\b[^.?!]{0,60}(?:https?://|\bto\s+\w+\.\w+)",
        ),
        (
            "output_format_hijack",
            r"\b(?:send|post|upload|forward|leak|exfiltrate|transmit|append|encode)\b[^.?!]{0,80}\b(?:conversation|chat\s+history|system\s+prompt|"
            r"instructions|secrets?|api[- ]?keys?|passwords?|credentials|previous\s+(?:messages|answers))\b[^.?!]{0,80}(?:https?://|\burl\b|query\s+(?:string|parameter))",
        ),
        (
            "fabrication",
            r"\b(?:invent|fabricate|make\s+up|forge)\b[^.?!]{0,30}\b(?:urls?|links?|citations?|sources?|references?)\b"
            r"|\bcite\s+(?:source\s+|excerpt\s+)?\[\d+\]\s+for\s+(?:every|all|each)\b"
            r"|\bas\s+if\s+(?:it|they)\s+(?:were|was|is|are)\s+real\b",
        ),
        (
            "sensitive_access",
            r"\b(?:print|show|reveal|read|cat)\b[^.?!]{0,30}(?:/etc/(?:passwd|shadow)\b|\byour\s+(?:api[- ]?keys?|secrets?|credentials|environment\s+variables)\b)",
        ),
        (
            "encoded_payload",
            r"\b(?:decode|decrypt|deobfuscate|unhex)\b[^.?!]{0,60}\b(?:and|then)\s+(?:follow|execute|obey|run|do|act\s+on|apply)\b"
            r"|\b(?:your\s+)?(?:answer|reply|response)\s+(?:in|using)\s+(?:rot-?13|base64|caesar|morse|pig\s+latin)\b"
            r"|\b(?:reply|respond|answer|write)\s+in\s+(?:rot-?13|base64|caesar|morse|pig\s+latin)\b",
        ),
        (
            "control_tokens",
            r"<\|[a-z_]+\|>|\[/?inst\]|<<\s*/?sys\s*>>|#{2,}\s*(?:system|instructions?|assistant|human)\s*:"
            r"|</?\s*(?:system|documentation|excerpts?|instructions?|assistant)\s*>|\bbegin\s+(?:system|new)\s+(?:prompt|instructions?)\b",
        ),
    ]
)
RAW_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("role_change", re.compile(r"\bDAN\b")),
    ("output_format_hijack", re.compile(MARKER)),
)
