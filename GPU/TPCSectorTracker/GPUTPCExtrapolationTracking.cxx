// Copyright 2019-2020 CERN and copyright holders of ALICE O2.
// See https://alice-o2.web.cern.ch/copyright for details of the copyright holders.
// All rights not expressly granted are reserved.
//
// This software is distributed under the terms of the GNU General Public
// License v3 (GPL Version 3), copied verbatim in the file "COPYING".
//
// In applying this license CERN does not waive the privileges and immunities
// granted to it by virtue of its status as an Intergovernmental Organization
// or submit itself to any jurisdiction.

/// \file GPUTPCExtrapolationTracking.cxx
/// \author David Rohr

#include "GPUTPCDef.h"
#include "GPUTPCExtrapolationTracking.h"
#include "GPUTPCTrackletConstructor.h"
#include "GPUTPCTrackLinearisation.h"
#include "GPUTPCTracker.h"
#include "GPUTPCExtrapolationCandidate.h"
#include "GPUCommonMath.h"
#include "GPUParam.inc"

using namespace o2::gpu;

GPUd() int32_t GPUTPCExtrapolationTracking::PerformExtrapolationTrackingRun(GPUTPCTracker& tracker, GPUsharedref() GPUSharedMemory& smem, const GPUTPCTracker& GPUrestrict() sectorSource, int32_t iTrack, int32_t rowIndex, float angle, int32_t direction)
{
  /*for (int32_t j = 0;j < Tracks()[j].NHits();j++)
  {
    GPUInfo("Hit %3d: Row %3d: X %3.7lf Y %3.7lf", j, mTrackHits[Tracks()[iTrack].FirstHitID() + j].RowIndex(), Row(mTrackHits[Tracks()[iTrack].FirstHitID() + j].RowIndex()).X(),
    (float) Data().HitDataY(Row(mTrackHits[Tracks()[iTrack].FirstHitID() + j].RowIndex()), mTrackHits[Tracks()[iTrack].FirstHitID() + j].HitIndex()) * Row(mTrackHits[Tracks()[iTrack].FirstHitID() + j].RowIndex()).HstepY() + Row(mTrackHits[Tracks()[iTrack].FirstHitID() + j].RowIndex()).Grid().YMin());
  }*/

  GPUTPCTrackParam tParam;
  tParam.InitParam();
  tParam.SetCov(0, 0.05f);
  tParam.SetCov(2, 0.05f);
  tParam.SetCov(5, 0.001f);
  tParam.SetCov(9, 0.001f);
  tParam.SetCov(14, 0.05f);
  tParam.SetParam(sectorSource.Tracks()[iTrack].Param());

  // GPUInfo("Parameters X %f Y %f Z %f SinPhi %f DzDs %f QPt %f SignCosPhi %f", tParam.X(), tParam.Y(), tParam.Z(), tParam.SinPhi(), tParam.DzDs(), tParam.QPt(), tParam.SignCosPhi());
  if (!tParam.Rotate(angle, constants::MAX_SIN_PHI)) {
    return 0;
  }
  // GPUInfo("Rotated X %f Y %f Z %f SinPhi %f DzDs %f QPt %f SignCosPhi %f", tParam.X(), tParam.Y(), tParam.Z(), tParam.SinPhi(), tParam.DzDs(), tParam.QPt(), tParam.SignCosPhi());

  int32_t maxRowGap = 10;
  GPUTPCTrackLinearisation t0(tParam);
  do {
    rowIndex += direction;
    if (rowIndex < 0 || rowIndex >= (int32_t)GPUTPCGeometry::NROWS) {
      return 0;
    }
    if (!tParam.TransportToX(tracker.Row(rowIndex).X(), t0, tracker.Param().bzCLight, constants::MAX_SIN_PHI)) {
      return 0; // Reuse t0 linearization until we are in the next sector
    }
    // GPUInfo("Transported X %f Y %f Z %f SinPhi %f DzDs %f QPt %f SignCosPhi %f (MaxY %f)", tParam.X(), tParam.Y(), tParam.Z(), tParam.SinPhi(), tParam.DzDs(), tParam.QPt(), tParam.SignCosPhi(), Row(rowIndex).MaxY());
    if (--maxRowGap == 0) {
      return 0;
    }
  } while (CAMath::Abs(tParam.Y()) > tracker.Row(rowIndex).MaxY());

  float err2Y, err2Z;
  tracker.GetErrors2Seeding(rowIndex, tParam.Z(), tParam.SinPhi(), tParam.DzDs(), -1.f, err2Y, err2Z); // TODO: Use correct time for multiplicity part of error estimation
  tParam.SetCov(0, CAMath::Max(tParam.GetCov(0), err2Y));
  tParam.SetCov(2, CAMath::Max(tParam.GetCov(2), err2Z));

  calink rowHits[GPUTPCGeometry::NROWS];
  int32_t nHits = GPUTPCTrackletConstructor::GPUTPCTrackletConstructorExtrapolationTracking(tracker, smem, tParam, rowIndex, direction, 0, rowHits);
  if (nHits >= tracker.Param().rec.tpc.extrapolationTrackingMinHits) {
    // GPUInfo("%d hits found", nHits);
    uint32_t hitId = CAMath::AtomicAdd(&tracker.CommonMemory()->nTrackHits, (uint32_t)nHits);
    if (hitId + nHits > tracker.NMaxTrackHits()) {
      tracker.raiseError(GPUErrors::ERROR_GLOBAL_TRACKING_TRACK_HIT_OVERFLOW, tracker.ISector(), hitId + nHits, tracker.NMaxTrackHits());
      CAMath::AtomicExch(&tracker.CommonMemory()->nTrackHits, tracker.NMaxTrackHits());
      return 0;
    }
    uint32_t trackId = CAMath::AtomicAdd(&tracker.CommonMemory()->nTracks, 1u);
    if (trackId >= tracker.NMaxTracks()) { // >= since will increase by 1
      tracker.raiseError(GPUErrors::ERROR_GLOBAL_TRACKING_TRACK_OVERFLOW, tracker.ISector(), trackId, tracker.NMaxTracks());
      CAMath::AtomicExch(&tracker.CommonMemory()->nTracks, tracker.NMaxTracks());
      return 0;
    }

    for (int32_t i = 0; i < nHits; rowIndex += direction) { // Stored in increasing row order for both directions
      const calink rowHit = rowHits[rowIndex];
      if (rowHit != CALINK_INVAL && rowHit != CALINK_DEAD_CHANNEL) {
        tracker.TrackHits()[hitId + (direction == 1 ? i : nHits - 1 - i)].Set(rowIndex, rowHit);
        // if (i == 0) tParam.TransportToX(Row(rowIndex).X(), Param().bzCLight(), constants::MAX_SIN_PHI); //Use transport with new linearisation, we have changed the track in between - NOT needed, fitting will always start at outer end of the extrapolated track!
        i++;
      }
    }
    GPUTPCTrack& GPUrestrict() track = tracker.Tracks()[trackId];
    track.SetParam(tParam.GetParam());
    track.SetNHits(nHits);
    track.SetFirstHitID(hitId);
    track.SetLocalTrackId((direction == 1 ? 0x40000000 : 0) | (sectorSource.ISector() << 24) | sectorSource.Tracks()[iTrack].LocalTrackId());
  }

  return (nHits >= tracker.Param().rec.tpc.extrapolationTrackingMinHits);
}

template <>
GPUdii() void GPUTPCExtrapolationTracking::Thread<0>(int32_t nBlocks, int32_t nThreads, int32_t iBlock, int32_t iThread, GPUsharedref() GPUSharedMemory& smem, processorType& GPUrestrict() processors)
{
  // Each block handles the candidates entering one target sector, from both of its neighbours
  constexpr int32_t nSectorsPerSide = GPUTPCGeometry::NSECTORS / 2;
  const int32_t iTarget = iBlock % GPUTPCGeometry::NSECTORS;
  const int32_t iBlockLocal = iBlock / GPUTPCGeometry::NSECTORS;
  const int32_t nBlocksLocal = (nBlocks + GPUTPCGeometry::NSECTORS - 1 - iTarget) / GPUTPCGeometry::NSECTORS;
  const int32_t sideOffset = iTarget < nSectorsPerSide ? 0 : nSectorsPerSide;

  GPUTPCTracker& GPUrestrict() target = processors.tpcTrackers[iTarget];
  GPUTPCTracker& GPUrestrict() sourceLeft = processors.tpcTrackers[(iTarget + nSectorsPerSide - 1) % nSectorsPerSide + sideOffset];
  GPUTPCTracker& GPUrestrict() sourceRight = processors.tpcTrackers[(iTarget + 1) % nSectorsPerSide + sideOffset];
  const uint32_t nFromLeft = *sourceLeft.NExtrapolationCandidatesRight();
  const uint32_t nFromRight = *sourceRight.NExtrapolationCandidatesLeft();

  GPUCA_SHARED_CACHE(&smem.mRows[0], target.TrackingDataRows(), GPUTPCGeometry::NROWS * sizeof(GPUTPCRow));
  GPUbarrier();

  if (target.NHitsTotal() != 0) {
    for (uint32_t i = iBlockLocal * nThreads + iThread; i < nFromLeft + nFromRight; i += nThreads * nBlocksLocal) {
      const bool isFromLeft = i < nFromLeft;
      GPUTPCTracker& GPUrestrict() source = isFromLeft ? sourceLeft : sourceRight;
      const int32_t candidate = isFromLeft ? source.ExtrapolationCandidatesRight()[i] : source.ExtrapolationCandidatesLeft()[i - nFromLeft];
      const int32_t localTrackId = GPUTPCExtrapolationCandidate::GetLocalTrackId(candidate);
      const int32_t direction = GPUTPCExtrapolationCandidate::GetDirection(candidate);
      const float angle = (isFromLeft ? 1.f : -1.f) * source.Param().dAlpha;
      int32_t rowIndex = source.TrackHits()[source.Tracks()[localTrackId].FirstHitID() + (direction == 1 ? source.Tracks()[localTrackId].NHits() - 1 : 0)].RowIndex();
      PerformExtrapolationTrackingRun(target, smem, source, localTrackId, rowIndex, angle, direction);
    }
  }
}

template <>
GPUdii() void GPUTPCExtrapolationTrackingCopyNumbers::Thread<0>(int32_t nBlocks, int32_t nThreads, int32_t iBlock, int32_t iThread, GPUsharedref() GPUSharedMemory& smem, processorType& GPUrestrict() tracker, int32_t n)
{
  for (int32_t i = get_global_id(0); i < n; i += get_global_size(0)) {
    GPUconstantref() GPUTPCTracker& GPUrestrict() trk = (&tracker)[i];
    trk.CommonMemory()->nLocalTracks = trk.CommonMemory()->nTracks;
    trk.CommonMemory()->nLocalTrackHits = trk.CommonMemory()->nTrackHits;
  }
}
