import React, { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Camera, CameraOff, Search } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { StatusBadge } from '../components/StatusBadge';

export const ScannerPage: React.FC = () => {
  const { t } = useTranslation();
  const [code, setCode] = useState('CN10-0001');
  const [result, setResult] = useState<any>(null);
  const [qrResult, setQrResult] = useState<any>(null);
  const [error, setError] = useState('');
  const [camActive, setCamActive] = useState(false);
  const [camNote, setCamNote] = useState('');
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((tr) => tr.stop());
      streamRef.current = null;
    }
    setCamActive(false);
  };

  useEffect(() => () => stopCamera(), []);

  const lookup = async (rawCode: string) => {
    const clean = rawCode.trim();
    if (!clean) return;
    setError('');
    setResult(null);
    setQrResult(null);
    try {
      if (clean.startsWith('LIBQR.')) {
        const res = await apiRequest('/api/v1/auth/qr-card/verify', {
          method: 'POST',
          body: JSON.stringify({ token: clean }),
        });
        setQrResult(res);
      } else {
        const res = await apiRequest(`/api/v1/copies/lookup/${encodeURIComponent(clean)}`);
        setResult(res);
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  const startCamera = async () => {
    setCamNote('');
    if (!('BarcodeDetector' in window)) {
      setCamNote(t('scanner.camUnsupported'));
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCamActive(true);
      const detector = new (window as any).BarcodeDetector();
      const tick = async () => {
        if (!streamRef.current || !videoRef.current) return;
        try {
          const hits = await detector.detect(videoRef.current);
          if (hits.length > 0) {
            const val = hits[0].rawValue;
            setCode(val);
            lookup(val);
            stopCamera();
            return;
          }
        } catch {
          /* ignore */
        }
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    } catch (err: any) {
      setCamNote(err.message || 'Camera unavailable');
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-eyebrow">{t('scanner.eyebrow')}</div>
          <h1>{t('scanner.title')}</h1>
          <p className="page-desc">{t('scanner.subtitle')}</p>
        </div>
        <button className={`btn ${camActive ? 'btn-danger' : 'btn-primary'}`} onClick={camActive ? stopCamera : startCamera}>
          {camActive ? <CameraOff size={15} /> : <Camera size={15} />}
          {camActive ? t('scanner.stopCam') : t('scanner.startCam')}
        </button>
      </div>

      {camNote && <div className="alert alert-info mb-4 text-sm">{camNote}</div>}

      <div className="grid-2">
        <div className="panel">
          <div style={{ background: '#11161d', borderRadius: 8, overflow: 'hidden', minHeight: 220, display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: 16 }}>
            <video ref={videoRef} style={{ width: '100%', maxHeight: 300, display: camActive ? 'block' : 'none' }} muted playsInline />
            {!camActive && <span className="text-muted text-sm mono">Camera Preview Idle</span>}
          </div>
          <label className="label">{t('scanner.manualLabel')}</label>
          <div className="flex gap-2">
            <input className="input mono" value={code} onChange={(e) => setCode(e.target.value)} placeholder="CN10-0001 or LIBQR...." />
            <button className="btn btn-primary" onClick={() => lookup(code)}>
              <Search size={15} /> {t('scanner.lookup')}
            </button>
          </div>
        </div>

        <div className="panel">
          <h3 className="mb-3">Scan Result</h3>
          {error && <div className="alert alert-err mb-3">{error}</div>}
          {qrResult && (
            <div className="alert alert-ok">
              <span>Valid Dynamic Reader Card: <strong className="mono">{qrResult.user_code}</strong></span>
            </div>
          )}
          {result && (
            <div>
              <div className="page-eyebrow mono">{result.copy.barcode}</div>
              <h2>{result.copy.book_title}</h2>
              <div className="text-sm text-secondary mb-3">{result.copy.book_author} · <span className="mono">{result.copy.isbn}</span></div>
              <div className="flex gap-2 wrap mb-3">
                <StatusBadge status={result.copy.status} />
                <span className="badge badge-neutral mono">{result.copy.branch_code}</span>
                <span className="badge badge-brass">{result.copy.shelf_location || 'Shelf N/A'}</span>
              </div>
              <div className="panel-subtle text-sm">
                <strong>{t('scanner.otherBranches')}:</strong>{' '}
                <span className="mono">{result.available_branches.join(', ') || 'None'}</span>
              </div>
            </div>
          )}
          {!error && !result && !qrResult && <div className="text-muted text-sm">{t('common.empty')}</div>}
        </div>
      </div>
    </div>
  );
};
