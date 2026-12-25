import React from 'react';
import { ClinicalReference } from '../../components/dentist/ClinicalReference';

export const DentistClinicalReferencePage: React.FC = () => (
  <div className="mx-auto max-w-6xl space-y-5">
    <header>
      <p className="results-eyebrow">Dental clinic</p>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight text-[#173f38]">Oral condition library</h1>
    </header>
    <ClinicalReference />
  </div>
);
