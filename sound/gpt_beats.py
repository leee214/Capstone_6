"""공개 BEATs Iter3+ AS2M에서 DCASE 클립의 고정 특징을 추출한다."""
import sys

import torch

from features import DATA_ROOT, FS
from gpt_embeddings import checkpoint_file, load_archive_embeddings


BEATS_KEY = 'beats_as2m_center4'
FEATURE_DIM = 768
REVISION = '5bdcf477f4d05b495e0512503b7d5692ab1e4568'
WEIGHTS_URL = 'https://huggingface.co/lpepino/beats_ckpts/resolve/main/BEATs_iter3_plus_AS2M.pt'
WEIGHTS_SHA = 'd43cbfad4d7b56381c061d7a24774f908d4d94c72961f6eb1d9090ff18cd8d34'
CODE_SHA = {
    'BEATs.py': '27f289db7c56ce26f2ceb50d3719854b91b2dec1c2830d8b1dd8de1bbee19eeb',
    'backbone.py': 'b8e6531bce652a8761fc6fdbca9b2be5ba07125b9aac4fa2e68d87be34198f65',
    'modules.py': 'edeb6b6cd6a784da749f932c3e0783c0bce556fc768d0d23a4d53d4b819eb424',
}


class BeatsEmbedding:
    """Microsoft 배포 추론 코드와 고정 체크포인트를 불러온다."""

    def __init__(self):
        """소스와 가중치의 해시를 확인하고 CPU 추론기를 준비한다."""
        code = DATA_ROOT / 'models' / f'beats-src-{REVISION[:7]}'
        root = f'https://raw.githubusercontent.com/microsoft/unilm/{REVISION}/beats'
        for name, digest in CODE_SHA.items():
            checkpoint_file(code / name, f'{root}/{name}', 'sha256', digest)
        weights = checkpoint_file(DATA_ROOT / 'models' / 'beats-iter3-plus-as2m.pt',
                                  WEIGHTS_URL, 'sha256', WEIGHTS_SHA)
        sys.path.insert(0, str(code))
        try:
            from BEATs import BEATs, BEATsConfig
        finally:
            sys.path.pop(0)
        checkpoint = torch.load(weights, weights_only=True, map_location='cpu')
        self.model = BEATs(BEATsConfig(checkpoint['cfg']))
        self.model.load_state_dict(checkpoint['model'])
        self.model.eval()

    @torch.inference_mode()
    def extract(self, waves):
        """CPU 추론용으로 16 kHz 클립의 가운데 4초를 고정해서 토큰 평균을 낸다."""
        waveforms = torch.as_tensor(waves, dtype=torch.float32)
        if waveforms.ndim != 2 or waveforms.shape[1] != FS * 10:
            raise ValueError('BEATs DCASE 입력은 16 kHz, 10초 모노 녹음이어야 합니다.')
        features, _ = self.model.extract_features(waveforms[:, 3 * FS:7 * FS].contiguous())
        return features.mean(dim=1).numpy()


def load_beats_embeddings(machine):
    """공식 ZIP 순서의 768차원 특징을 만들고 외부 캐시를 사용한다."""
    torch.set_num_threads(8)
    return load_archive_embeddings(machine, 12, BEATS_KEY, FEATURE_DIM, BeatsEmbedding)
