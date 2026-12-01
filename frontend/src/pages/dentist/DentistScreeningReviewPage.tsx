/**
 * OraVisionAI — Dentist Screening Review
 *
 * A sticky case summary, then the photograph beside the dentist's assessment, so the
 * image and the decision stay on screen together. Supporting detail is collapsed below.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Info } from 'lucide-react';
import { useDentistAssessment } from '../../hooks/useDentistAssessment';
import { AssessmentSuggestion, DentistAssessmentForm } from '../../components/dentist/DentistAssessmentForm';
import { ClinicalReference } from '../../components/dentist/ClinicalReference';
import { ClassScores } from '../../components/review/ClassScores';
import { Collapsible } from '../../components/review/Collapsible';
import { ImageViewer } from '../../components/review/ImageViewer';
import { ReviewSummaryBar } from '../../components/review/ReviewSummaryBar';
import { ReportActionCard } from '../../components/screening/ReportActionCard';
import { ErrorState } from '../../components/feedback/ErrorState';
import { Alert } from '../../components/ui/Alert';
import { initiatePatientConversation } from '../../api/communicationEndpoints';
import { createReviewHeatmap } from '../../api/dentistEndpoints';
import { getArtifactSignedUrl } from '../../api/screeningEndpoints';
import { ScreeningReviewResponse } from '../../types/screening';
import { className, formatMoment, formatScore, rankScores, riskHabits } from '../../utils/review';

type XaiRecord = ScreeningReviewResponse['xai_results'][number];

function suggestionFor(review: ScreeningReviewResponse): AssessmentSuggestion | null {
  const { ranked, lowSeparation } = rankScores(review.primary_prediction?.probabilities);
  if (!ranked.length) return null;
  const describe = (index: number) => `${className(ranked[index])} (model score ${formatScore(ranked[index].probability)})`;
  const biopsy = riskHabits(review.patient_lifestyle).highRisk
    ? ' The patient reports high-risk habits: consider biopsy regardless of the AI score.'
    : '';
  return {
    diagnosis_notes: lowSeparation
      ? `AI screening is undecided between ${describe(0)} and ${describe(1)}. To be confirmed clinically.`
      : `AI screening suggests ${describe(0)}. To be confirmed clinically.`,
    treatment_recommendation: `Confirm by clinical examination before treatment.${biopsy}`,
  };
}

const ReviewSkeleton = () => (
  <div className="space-y-4" role="status" aria-label="Loading case">
    <div className="h-40 animate-pulse rounded-lg bg-slate-200" />
    <div className="grid gap-4 lg:grid-cols-12">
      <div className="h-[480px] animate-pulse rounded-lg bg-slate-200 lg:col-span-7" />
      <div className="h-[480px] animate-pulse rounded-lg bg-slate-200 lg:col-span-5" />
    </div>
  </div>
);

export const DentistScreeningReviewPage: React.FC = () => {
  const { screeningId = '' } = useParams<{ screeningId: string }>();
  const navigate = useNavigate();
  const {
    reviewPackage: review, loadingReview, reviewError, reloadReview, assessment, isFinalized, savingDraft, finalizing,
    assessmentError, saveDraft, finalizeAssessment, generatingReport, reportData, reportError, generateReport, downloadReport,
  } = useDentistAssessment(screeningId);

  const [imageIndex, setImageIndex] = useState(0);
  const [urls, setUrls] = useState<Record<string, string>>({});
  const [created, setCreated] = useState<XaiRecord[]>([]);
  const [creatingHeatmap, setCreatingHeatmap] = useState<string | null>(null);
  const [heatmapError, setHeatmapError] = useState<{ method: string; message: string } | null>(null);
  const [messaging, setMessaging] = useState(false);
  const [messageError, setMessageError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const [barHeight, setBarHeight] = useState(144);
  const onHeight = useCallback((height: number) => setBarHeight(height), []);

  useEffect(() => {
    window.scrollTo(0, 0);
    setCreated([]);
    setImageIndex(0);
    setHeatmapError(null);
  }, [screeningId]);

  // Short-lived links for the photographs and saved heatmaps.
  useEffect(() => {
    if (!review) return;
    let active = true;
    const paths = [
      ...review.images.map((image) => image.storage_path),
      ...[...review.xai_results, ...created].map((item) => item.overlay_image_storage_path),
    ].filter(Boolean);
    Promise.all(paths.map((path) =>
      getArtifactSignedUrl(screeningId, path)
        .then((result) => [path, result.signed_url] as const)
        // A link that cannot load shows the "Image unavailable" state.
        .catch(() => [path, 'data:image/png;base64,unavailable'] as const),
    )).then((entries) => {
      if (active) setUrls(Object.fromEntries(entries));
    });
    return () => { active = false; };
  }, [screeningId, review, created]);

  if (loadingReview && !review) return <ReviewSkeleton />;
  if (!review) {
    return (
      <ErrorState title="Could not open this case" message={reviewError || 'This screening was not found or you cannot review it.'} onRetry={reloadReview} />
    );
  }

  const image = review.images[imageIndex] || review.images[0];
  const onThisImage = (item: { screening_image_id?: string | null }) =>
    !item.screening_image_id || item.screening_image_id === image?.id;
  const allXai = [...created, ...review.xai_results];
  const heatmaps = allXai
    .filter(onThisImage)
    .filter((item, index, all) => all.findIndex((other) => other.method === item.method) === index)
    .map((item) => ({ method: item.method, url: urls[item.overlay_image_storage_path] }));

  const createHeatmap = async (method: string) => {
    setCreatingHeatmap(method);
    setHeatmapError(null);
    try {
      const response = await createReviewHeatmap(screeningId, method);
      setCreated((previous) => [...response.results, ...previous.filter((item) => item.method !== method)]);
    } catch (error) {
      setHeatmapError({ method, message: error instanceof Error ? error.message : 'The heatmap could not be created.' });
    } finally {
      setCreatingHeatmap(null);
    }
  };

  const message = async () => {
    setMessaging(true);
    setMessageError(null);
    try {
      const conversation = await initiatePatientConversation(review.patient_id);
      navigate(`/dentist/messages/${conversation.id}`);
    } catch (error) {
      setMessageError(error instanceof Error ? error.message : 'Unable to open a message thread.');
    } finally {
      setMessaging(false);
    }
  };

  const download = async () => {
    setDownloading(true);
    try {
      const report = reportData || (await generateReport());
      await downloadReport(report.id, `${report.report_number}.pdf`);
    } catch {
      // Shown through reportError.
    } finally {
      setDownloading(false);
    }
  };

  const risk = review.risk_assessment;
  const prediction = review.primary_prediction;
  const footer = assessment?.dentist_name
    ? [
        assessment.dentist_name,
        assessment.dentist_clinic,
        assessment.finalized_at ? `Finalized ${formatMoment(assessment.finalized_at)}` : 'Not finalized',
      ].filter(Boolean).join(' · ')
    : null;
  // Both columns stay just below the sticky summary while the page scrolls.
  const columnStyle = { '--column-top': `${barHeight + 72}px` } as React.CSSProperties;

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <ReviewSummaryBar
        review={review} assessment={assessment} messaging={messaging} downloading={downloading || generatingReport}
        onBack={() => navigate('/dentist/appointments')}
        onMessage={() => void message()} onDownload={() => void download()}
        onConsultation={(id) => navigate(`/dentist/consultations/${id}`)} onHeight={onHeight}
      />

      {(messageError || reportError) && <Alert variant="danger">{messageError || reportError}</Alert>}

      <div className="grid items-start gap-4 lg:grid-cols-12">
        <div className="min-w-0 space-y-4 lg:sticky lg:top-[var(--column-top)] lg:col-span-7" style={columnStyle}>
          <ImageViewer
            imageKey={image?.id || ''}
            src={image ? urls[image.storage_path] : undefined}
            frameHeight={`clamp(280px, calc(100vh - ${barHeight + 232}px), 640px)`}
            detections={review.yolo_detections.filter(onThisImage)}
            heatmaps={heatmaps}
            creatingHeatmap={creatingHeatmap}
            heatmapError={heatmapError}
            onCreateHeatmap={(method) => void createHeatmap(method)}
          />
          {review.images.length > 1 && (
            <div className="flex flex-wrap gap-2" aria-label="Photographs">
              {review.images.map((item, index) => (
                <button key={item.id} type="button" aria-current={index === imageIndex} onClick={() => setImageIndex(index)}
                  className={`rounded-lg border px-4 py-2 text-sm ${index === imageIndex ? 'border-slate-900 bg-slate-900 text-white' : 'border-slate-200 bg-white'}`}>
                  Photo {index + 1}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Scrolls on its own when taller than the screen. */}
        <div
          className="min-w-0 space-y-4 lg:sticky lg:top-[var(--column-top)] lg:col-span-5 lg:max-h-[var(--panel-height)] lg:overflow-y-auto"
          style={{ ...columnStyle, '--panel-height': `max(320px, calc(100vh - ${barHeight + 88}px))` } as React.CSSProperties}
        >
          {review.patient_notes && (
            <p className="break-words rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-900">
              <span className="font-semibold">Patient&rsquo;s concern: </span>{review.patient_notes}
            </p>
          )}
          <DentistAssessmentForm
            assessment={assessment} isFinalized={isFinalized} savingDraft={savingDraft} finalizing={finalizing}
            assessmentError={assessmentError} suggestion={suggestionFor(review)}
            onSaveDraft={saveDraft} onFinalize={finalizeAssessment}
          />
        </div>
      </div>

      {prediction?.probabilities && (
        <Collapsible title="All AI class scores" hint="Top 3 of the seven categories, with the rest on request">
          <ClassScores probabilities={prediction.probabilities} />
        </Collapsible>
      )}

      {risk && (
        <Collapsible title="Triage reasoning" hint={`Priority: ${risk.risk_level}`}>
          <div className="space-y-4 text-sm text-slate-900">
            <p>{risk.summary}</p>
            <p><span className="font-semibold">Recommended action: </span>{risk.recommended_action}</p>
            <ul className="list-disc space-y-2 pl-6 text-slate-700">
              {risk.contributing_factors?.map((factor, index) => <li key={index}>{factor.observation}</li>)}
            </ul>
          </div>
        </Collapsible>
      )}

      <Collapsible title="Clinical reference and treatments" hint="Unreviewed text with medicines and doses. Closed until you open it.">
        <ClinicalReference key={screeningId} predicted={prediction?.predicted_class} probabilities={prediction?.probabilities} />
      </Collapsible>

      <Collapsible title="Clinical report (PDF)" hint={reportData ? reportData.report_number : 'Create or download the report'}>
        <ReportActionCard
          report={reportData} isGenerating={generatingReport} isDownloading={downloading}
          onGenerateReport={async () => { await generateReport(true); }}
          onDownloadReport={(reportId, filename) => downloadReport(reportId, filename)}
          isScreeningCompleted={review.screening_status === 'completed'}
        />
      </Collapsible>

      <Collapsible title="Technical details">
        <dl className="grid gap-4 text-sm sm:grid-cols-2">
          {[
            ['Screening ID', screeningId],
            ['Classification model', 'EfficientNetB0, seven classes'],
            ['Analysis time', prediction?.inference_duration_ms != null ? `${prediction.inference_duration_ms} ms` : 'Not recorded'],
            ['Detected regions', String(review.yolo_detections.length)],
            ['Heatmaps', allXai.map((item) => `${item.method}${item.target_layer ? ` (${item.target_layer})` : ''}`).join(', ') || 'None saved'],
            ['Photograph', image ? [image.file_name, image.image_width && image.image_height ? `${image.image_width}×${image.image_height} px` : ''].filter(Boolean).join(' · ') : 'None'],
          ].map(([term, value]) => (
            <div key={term}>
              <dt className="text-slate-600">{term}</dt>
              <dd className="break-all text-slate-900">{value}</dd>
            </div>
          ))}
        </dl>
      </Collapsible>

      <footer className="space-y-2 border-t border-slate-200 pt-4 text-sm text-slate-600">
        {footer && <p>{footer}</p>}
        <p className="flex items-start gap-2">
          <Info className="mt-1 h-4 w-4 shrink-0" aria-hidden="true" />
          Decision support only. Confirm findings clinically, and by histology or imaging where needed.
        </p>
      </footer>
    </div>
  );
};

export default DentistScreeningReviewPage;
